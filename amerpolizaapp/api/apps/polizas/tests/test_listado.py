"""HU-012: listado, filtros, conteos, alcance (todas las sedes) y alta común (services)."""

from datetime import timedelta

import pytest

from apps.catalogos.tests.lineas import Linea
from apps.clientes.models import Cliente
from apps.core.models import Bitacora
from apps.polizas import services
from apps.polizas.models import Poliza
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")


@pytest.fixture
def admin(crear_usuario, crear_sede):
    return crear_usuario(sede=crear_sede("Duitama"))


@pytest.fixture
def asesor_tunja(crear_usuario, crear_sede):
    return crear_usuario(
        correo="asesor.tunja@amerseguros.com",
        nombre="Asesor Tunja",
        rol=Usuario.Rol.ASESOR,
        sede=crear_sede("Tunja"),
    )


@pytest.fixture
def cartera(crear_poliza):
    """Una póliza por chip: vigente, por vencer (12 días), vencida (26 días) y nueva."""
    return {
        "vigente": crear_poliza(numero="VIG-1", inicio=-120, fin=245),
        "por_vencer": crear_poliza(numero="VEN-1", inicio=-353, fin=12),
        "vencida": crear_poliza(numero="VDA-1", inicio=-391, fin=-26),
        "nueva": crear_poliza(numero="NUE-1", inicio=0, fin=363, fecha_expedicion=HOY),
        "renovada": crear_poliza(
            numero="REN-1", inicio=0, fin=325, es_renovacion=True, fecha_expedicion=HOY
        ),
    }


def numeros(pagina) -> set[str]:
    return {fila["numero"] for fila in pagina.resultados}


def test_hu012_ca1_cada_fila_trae_estado_avance_y_dias(admin, cartera):
    pagina = services.listar_polizas(admin, services.Filtros())
    filas = {f["numero"]: f for f in pagina.resultados}
    assert filas["VEN-1"]["estado_vigencia"] == "Por vencer"
    assert filas["VEN-1"]["etiqueta_dias"] == "Vence en 12 días"
    assert filas["VDA-1"]["etiqueta_dias"] == "Vencida hace 26 días"
    assert filas["VIG-1"]["etiqueta_dias"] == "245 días restantes"
    assert filas["VIG-1"]["avance"] == 33
    assert filas["VDA-1"]["avance"] == 100


def test_hu012_ca2_chip_por_vencer_y_conteo_filtrado(admin, cartera):
    pagina = services.listar_polizas(admin, services.Filtros(estado="por_vencer"))
    assert numeros(pagina) == {"VEN-1"}
    assert pagina.total == 1
    assert pagina.total_agencia == 5
    assert pagina.conteos == {
        "todas": 5,
        "vigente": 3,
        "por_vencer": 1,
        "vencida": 1,
        "no_renovable": 0,
        "nueva": 1,
        "cancelada": 0,  # HU-045
    }


@pytest.mark.parametrize(
    ("estado", "esperados"),
    [
        ("vigente", {"VIG-1", "NUE-1", "REN-1"}),
        ("vencida", {"VDA-1"}),
        ("nueva", {"NUE-1"}),
    ],
)
def test_hu012_ca2_cada_chip_filtra_su_estado(admin, cartera, estado, esperados):
    assert numeros(services.listar_polizas(admin, services.Filtros(estado=estado))) == esperados


def test_hu012_d1_cancelada_y_renovada_no_cuentan_en_los_chips_de_vigencia(admin, crear_poliza):
    crear_poliza(numero="CAN-1", fin=10, estado=Poliza.Estado.CANCELADA)
    crear_poliza(numero="RNV-1", fin=-5, estado=Poliza.Estado.RENOVADA)
    pagina = services.listar_polizas(admin, services.Filtros())
    assert pagina.conteos["todas"] == 2
    assert pagina.conteos["por_vencer"] == pagina.conteos["vencida"] == 0
    assert {f["estado_vigencia"] for f in pagina.resultados} == {"Cancelada", "Renovada"}


def test_hu012_ca3_aseguradora_y_ramo_con_chip_activo(
    admin, crear_poliza, crear_aseguradora, crear_ramo
):
    otra = crear_aseguradora(nombre="Otra Aseguradora", nit="860.004.875-6")
    vida = crear_ramo(principal=Linea.VIDA, subramo="Vida Grupo")
    objetivo = crear_poliza(numero="OBJ-1", aseguradora=otra, ramo=vida, fin=10)
    crear_poliza(numero="X-1", aseguradora=otra, ramo=vida, fin=200)  # otro estado
    crear_poliza(numero="X-2", aseguradora=otra, fin=10)  # otro ramo
    crear_poliza(numero="X-3", ramo=vida, fin=10)  # otra aseguradora
    filtros = services.Filtros(estado="por_vencer", aseguradora=otra.pk, ramo=vida.pk)
    pagina = services.listar_polizas(admin, filtros)
    assert [f["id"] for f in pagina.resultados] == [objetivo.pk]
    assert pagina.conteos["todas"] == 2


def test_hu012_ca3_opciones_de_los_selectores(admin, crear_poliza, crear_aseguradora, crear_ramo):
    zeta = crear_aseguradora(nombre="Zeta Seguros", nit="860.004.875-6")
    crear_poliza(aseguradora=zeta, ramo=crear_ramo(principal=Linea.VIDA, subramo="Vida"))
    crear_poliza()
    pagina = services.listar_polizas(admin, services.Filtros())
    assert [a["nombre"] for a in pagina.aseguradoras] == ["Aseguradora Uno", "Zeta Seguros"]
    assert [r["nombre"] for r in pagina.ramos] == ["Autos/Vehículos · Livianos", "Vida"]


def test_hu012_ca5_marcas_nueva_y_renov(admin, cartera):
    filas = {f["numero"]: f for f in services.listar_polizas(admin, services.Filtros()).resultados}
    assert (filas["NUE-1"]["nueva"], filas["NUE-1"]["renovacion"]) == (True, False)
    assert (filas["REN-1"]["nueva"], filas["REN-1"]["renovacion"]) == (False, True)
    assert (filas["VIG-1"]["nueva"], filas["VIG-1"]["renovacion"]) == (False, False)


def test_hu012_rn4_paginacion_de_25_y_total_filtrado(admin, crear_poliza):
    for _ in range(27):
        crear_poliza()
    primera = services.listar_polizas(admin, services.Filtros())
    assert (len(primera.resultados), primera.total, primera.paginas) == (25, 27, 2)
    segunda = services.listar_polizas(admin, services.Filtros(), pagina=2)
    assert len(segunda.resultados) == 2
    fuera = services.listar_polizas(admin, services.Filtros(), pagina=99, tam=500)
    assert (fuera.pagina, fuera.tam, len(fuera.resultados)) == (1, 100, 27)


def test_orden_por_expedicion_descendente(admin, crear_poliza):
    vieja = crear_poliza(inicio=-100)
    reciente = crear_poliza(inicio=-1)
    ids = [f["id"] for f in services.listar_polizas(admin, services.Filtros()).resultados]
    assert ids == [reciente.pk, vieja.pk]


def test_busqueda_por_numero_o_cliente(admin, crear_poliza, crear_cliente_poliza):
    crear_poliza(numero="994-0024-14")
    crear_poliza(cliente=crear_cliente_poliza(nombre="Constructora Los Cerros SAS"))
    crear_poliza(numero="OTRA-1")
    assert len(services.listar_polizas(admin, services.Filtros(q="994-0024")).resultados) == 1
    assert len(services.listar_polizas(admin, services.Filtros(q="cerros")).resultados) == 1


def test_resumen_aplica_los_filtros_salvo_el_estado(admin, cartera):
    assert services.resumen(admin, services.Filtros(estado="vencida")) == {
        "todas": 5,
        "vigente": 3,
        "por_vencer": 1,
        "vencida": 1,
        "no_renovable": 0,
        "nueva": 1,
        "cancelada": 0,  # HU-045
    }


def test_condicion_de_estado_desconocida():
    with pytest.raises(ValueError, match="desconocido"):
        services._condicion_estado("otro", HOY)


# --- alcance por sede (D4) ------------------------------------------------------------------


def test_hu012_d4_todo_perfil_ve_las_polizas_de_todas_las_sedes(admin, asesor_tunja, crear_poliza):
    duitama = crear_poliza(numero="DUI-1", sede=admin.sede, asesor=admin)
    tunja = crear_poliza(numero="TUN-1", sede=asesor_tunja.sede, asesor=asesor_tunja)
    assert set(services.polizas_visibles(admin)) == {duitama, tunja}
    assert set(services.polizas_visibles(asesor_tunja)) == {duitama, tunja}
    pagina = services.listar_polizas(asesor_tunja, services.Filtros())
    assert (pagina.total, pagina.total_agencia, numeros(pagina)) == (2, 2, {"DUI-1", "TUN-1"})


@pytest.mark.parametrize("rol", [Usuario.Rol.COBROS, Usuario.Rol.TECNICO])
def test_hu012_d4_cobros_y_el_tecnico_tambien_ven_todas(
    rol, crear_usuario, crear_poliza, crear_sede
):
    tunja, duitama = crear_sede("Tunja"), crear_sede("Duitama")
    usuario = crear_usuario(correo=f"{rol}.tunja@amerseguros.com".lower(), rol=rol, sede=tunja)
    crear_poliza(sede=tunja)
    crear_poliza(sede=duitama)
    assert services.polizas_visibles(usuario).count() == 2


def test_hu012_d4_cuenta_sin_sede_ve_todas(crear_usuario, crear_poliza, crear_sede):
    sin_sede = crear_usuario(correo="sin.sede@amerseguros.com", rol=Usuario.Rol.COBROS, sede=None)
    crear_poliza(sede=crear_sede("Duitama"))
    crear_poliza()
    assert services.polizas_visibles(sin_sede).count() == 2


# --- presentación ---------------------------------------------------------------------------


def test_nombre_del_ramo_sin_repetir_el_principal(crear_ramo):
    assert services.nombre_ramo(crear_ramo(Linea.CUMPLIMIENTO, "Cumplimiento")) == ("Cumplimiento")
    assert services.nombre_ramo(crear_ramo(Linea.CUMPLIMIENTO, "Seriedad")) == (
        "Cumplimiento · Seriedad"
    )


def test_fila_con_asesor_y_sin_asesor(crear_poliza, admin):
    con = services.fila(crear_poliza(asesor=admin), HOY)
    sin = services.fila(crear_poliza(), HOY)
    assert (con["asesor"], sin["asesor"]) == ("Laura Gómez", None)


def test_hoy_es_la_fecha_local(monkeypatch):
    monkeypatch.undo()
    from django.utils import timezone

    assert services.hoy() == timezone.localdate()


# --- alta común (D6) ------------------------------------------------------------------------


def _nueva(crear_poliza, **extra) -> Poliza:
    """Una póliza sin guardar, con los catálogos de la fábrica."""
    plantilla = crear_poliza()
    return Poliza(
        numero=extra.pop("numero", "ALTA-1"),
        aseguradora=plantilla.aseguradora,
        ramo=plantilla.ramo,
        fecha_inicio=HOY - timedelta(days=extra.pop("inicio", 1)),
        fecha_fin=HOY + timedelta(days=extra.pop("fin", 300)),
        prima_neta=plantilla.prima_neta,
        **extra,
    )


def test_hu009_rn2_alta_en_vigor_pasa_el_prospecto_a_cliente(
    admin, crear_poliza, crear_cliente_poliza
):
    prospecto = crear_cliente_poliza(estado=Cliente.Estado.PROSPECTO)
    poliza = services.registrar_alta(admin, _nueva(crear_poliza, cliente=prospecto))
    prospecto.refresh_from_db()
    assert prospecto.estado == Cliente.Estado.CLIENTE
    assert poliza.creado_por == admin
    evento = Bitacora.objects.get(entidad="polizas.Poliza", entidad_id=str(poliza.pk))
    assert evento.resumen == "Registró la póliza ALTA-1"


def test_hu009_rn2_alta_vencida_no_cambia_al_prospecto(admin, crear_poliza, crear_cliente_poliza):
    prospecto = crear_cliente_poliza(estado=Cliente.Estado.PROSPECTO)
    services.registrar_alta(admin, _nueva(crear_poliza, cliente=prospecto, inicio=400, fin=-10))
    prospecto.refresh_from_db()
    assert prospecto.estado == Cliente.Estado.PROSPECTO
