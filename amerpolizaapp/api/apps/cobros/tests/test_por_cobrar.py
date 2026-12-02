"""HU-033: listado Por cobrar (apps.cobros, design D10)."""

from datetime import timedelta
from decimal import Decimal

import pytest

from apps.cobros import services
from apps.polizas import cobros, cuotas
from apps.polizas.models import Poliza
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal
P = Poliza.Periodicidad


@pytest.fixture
def cobrador(crear_usuario):
    return crear_usuario(
        correo="julian.castro@amerseguros.com", nombre="Julián Castro", rol=Usuario.Rol.COBROS
    )


@pytest.fixture
def cartera(crear_poliza, crear_aseguradora, crear_vendedor, crear_cliente_poliza, cobrador):
    """Tres pólizas de 1.200.000:

    - `mensual` (aseguradora Uno, vendedor Ana): empezó hace 100 días → 3 cuotas vencidas y 9 por
      vencer; con un abono de 150.000 (cuota 1 pagada, cuota 2 parcial vencida).
    - `anual` (aseguradora Dos, vendedor Beto): empieza hoy → 1 cuota pendiente.
    - `cancelada`: no se cobra.
    """
    uno = crear_aseguradora("Aseguradora Uno")
    dos = crear_aseguradora("Aseguradora Dos")
    ana, beto = crear_vendedor(nombre="Ana Vendedora"), crear_vendedor(nombre="Beto Vendedor")
    cliente = crear_cliente_poliza(nombre="Constructora Andina SAS", documento="900.123.456-7")

    def _poliza(periodicidad, aseguradora, vendedor, inicio, **extra):
        poliza = crear_poliza(
            inicio=inicio, fin=inicio + 365, aseguradora=aseguradora, vendedor=vendedor, **extra
        )
        poliza.periodicidad = periodicidad
        poliza.total_pagar = D("1200000")
        poliza.save()
        cuotas.sincronizar(poliza)
        return poliza

    mensual = _poliza(P.MENSUAL, uno, ana, -100, cliente=cliente)
    anual = _poliza(P.ANUAL, dos, beto, 0)
    cancelada = _poliza(P.UNICA, uno, ana, -100, estado=Poliza.Estado.CANCELADA)
    cobros.registrar_pago(cobrador, mensual.pk, {"valor": D("150000")})
    return {"mensual": mensual, "anual": anual, "cancelada": cancelada, "uno": uno, "dos": dos,
            "ana": ana, "beto": beto}  # fmt: skip


def listar(usuario, **filtros):
    pagina = filtros.pop("pagina", 1)
    tam = filtros.pop("tam", services.TAM_PAGINA)
    return services.listar(usuario, services.Filtros(**filtros), pagina, tam)


def test_hu033_lista_las_cuotas_con_saldo_ordenadas_por_vencimiento(cartera, cobrador):
    datos = listar(cobrador)

    filas = datos["resultados"]
    # 11 de la mensual (la 1 está pagada) + 1 de la anual; nada de la cancelada.
    assert datos["total"] == 12 and len(filas) == 12
    assert [f["fecha_vencimiento"] for f in filas] == sorted(f["fecha_vencimiento"] for f in filas)
    primera = filas[0]
    assert (primera["etiqueta"], primera["estado"], primera["saldo"]) == (
        "2/12",
        "Vencida",
        D("50000"),
    )
    assert primera["cliente"] == "Constructora Andina SAS"
    assert primera["aseguradora"] == "Aseguradora Uno"
    assert primera["vendedor"] == "Ana Vendedora"
    assert primera["dias_mora"] == (HOY - primera["fecha_vencimiento"]).days > 0
    assert cartera["cancelada"].pk not in {f["poliza_id"] for f in filas}
    assert datos["conteos"] == {"todas": 12, "vencida": 2, "parcial": 0, "pendiente": 10}
    assert datos["totales"] == {"saldo": D("2250000"), "vencido": D("150000")}
    assert [a["nombre"] for a in datos["aseguradoras"]] == ["Aseguradora Dos", "Aseguradora Uno"]
    assert [v["nombre"] for v in datos["vendedores"]] == ["Ana Vendedora", "Beto Vendedor"]


def test_hu033_filtros_combinados_y_conteos_con_los_demas_filtros(cartera, cobrador):
    datos = listar(cobrador, estado="vencida", aseguradora=cartera["uno"].pk)
    assert {f["estado"] for f in datos["resultados"]} == {"Vencida"}
    assert datos["total"] == 2
    assert datos["conteos"]["pendiente"] == 9  # misma aseguradora, sin el estado

    assert listar(cobrador, vendedor=cartera["beto"].pk)["total"] == 1
    hasta = HOY + timedelta(days=40)
    rango = listar(cobrador, desde=HOY, hasta=hasta)["resultados"]
    assert rango and all(HOY <= f["fecha_vencimiento"] <= hasta for f in rango)
    assert listar(cobrador, estado="parcial")["total"] == 0


def test_hu033_busca_por_poliza_cliente_o_documento(cartera, cobrador):
    mensual = cartera["mensual"]
    assert listar(cobrador, q=mensual.numero.lower())["total"] == 11
    assert listar(cobrador, q="constructora andina")["total"] == 11
    assert listar(cobrador, q="900123456")["total"] == 11
    assert listar(cobrador, q="nadie así")["total"] == 0
    assert listar(cobrador, q="  ")["total"] == 12


def test_hu033_paginacion(cartera, cobrador):
    primera = listar(cobrador, tam=5)
    assert (primera["paginas"], len(primera["resultados"])) == (3, 5)
    ultima = listar(cobrador, tam=5, pagina=99)
    assert ultima["pagina"] == 3 and len(ultima["resultados"]) == 2


def test_hu033_endpoint_y_permisos(cartera, cobrador, cliente_de, crear_usuario):
    respuesta = cliente_de(cobrador).get("/api/cobros/por-cobrar?estado=vencida&tam=1")
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["total"] == 2 and len(cuerpo["resultados"]) == 1
    assert cuerpo["resultados"][0]["etiqueta"] == "2/12"

    asesor = crear_usuario(correo="asesor@amerseguros.com", rol=Usuario.Rol.ASESOR)
    assert cliente_de(asesor).get("/api/cobros/por-cobrar").status_code == 200
    # HU-049: el Técnico también consulta la cartera; un perfil desconocido no.
    tecnico = crear_usuario(correo="tecnico@amerseguros.com", rol=Usuario.Rol.TECNICO)
    assert cliente_de(tecnico).get("/api/cobros/por-cobrar").status_code == 200
    heredado = crear_usuario(correo="heredado@amerseguros.com", rol="Recepción")
    assert cliente_de(heredado).get("/api/cobros/por-cobrar").status_code == 403
    invalido = cliente_de(cobrador).get("/api/cobros/por-cobrar?estado=rara")
    assert invalido.status_code == 422


# --- HU-047: filtros múltiples ---------------------------------------------------------------


def test_hu047_varios_estados_a_la_vez(cartera, cobrador):
    datos = listar(cobrador, estado=["vencida", "pendiente"])
    assert datos["total"] == 12
    assert {f["estado"] for f in datos["resultados"]} == {"Vencida", "Pendiente"}
    assert listar(cobrador, estado=["vencida", "parcial"])["total"] == 2


def test_hu047_varias_aseguradoras_y_excluir_vendedor(cartera, cobrador):
    ambas = [cartera["uno"].pk, cartera["dos"].pk]
    assert listar(cobrador, aseguradora=ambas)["total"] == 12
    assert listar(cobrador, aseguradora_excluir=[cartera["uno"].pk])["total"] == 1
    sin_ana = listar(cobrador, vendedor_excluir=cartera["ana"].pk)
    assert {f["vendedor"] for f in sin_ana["resultados"]} == {"Beto Vendedor"}
    # Los totales siguen al filtro completo.
    assert sin_ana["totales"]["saldo"] == D("1200000")


def test_hu047_endpoint_con_la_convencion_comun(cartera, cobrador, cliente_de):
    cliente = cliente_de(cobrador)
    uno, dos = cartera["uno"].pk, cartera["dos"].pk
    r = cliente.get(f"/api/cobros/por-cobrar?aseguradora={uno}&aseguradora={dos}&estado=vencida")
    assert r.status_code == 200 and r.json()["total"] == 2
    r = cliente.get(f"/api/cobros/por-cobrar?estado=vencida,pendiente&aseguradora_excluir={uno}")
    assert r.json()["total"] == 1
    # Un solo valor, como antes.
    assert cliente.get(f"/api/cobros/por-cobrar?aseguradora={dos}").json()["total"] == 1
    assert cliente.get("/api/cobros/por-cobrar?vendedor=x").status_code == 422


def test_hu047_varios_valores_no_agregan_consultas(cartera, cobrador):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    def consultas(**filtros) -> int:
        with CaptureQueriesContext(connection) as contexto:
            listar(cobrador, **filtros)
        return len(contexto.captured_queries)

    uno, dos = cartera["uno"].pk, cartera["dos"].pk
    assert consultas(aseguradora=[uno, dos], vendedor_excluir=[1]) == consultas(aseguradora=uno)
    # Con dos estados el total se cuenta aparte (los chips podrían solaparse): una más.
    assert consultas(estado=["vencida", "parcial"]) == consultas(estado="vencida") + 1
