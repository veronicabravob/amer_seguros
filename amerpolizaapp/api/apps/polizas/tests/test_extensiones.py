"""HU-012 design D6: puntos de extensión de clientes, aseguradoras, ramos y sedes con pólizas
reales (antes devolvían 0 o vacío)."""

import pytest

from apps.catalogos import services as catalogos
from apps.clientes import services as clientes
from apps.clientes.models import Cliente
from apps.core.excepciones import ReglaDeNegocio
from apps.polizas.models import Poliza
from apps.sedes import services as sedes

pytestmark = pytest.mark.usefixtures("hoy_fijo")


@pytest.fixture
def tomador(crear_cliente_poliza):
    return crear_cliente_poliza(nombre="Tomador Con Pólizas SAS")


def test_hu008_conteo_de_polizas_como_tomador_o_asegurado_sin_duplicar(
    tomador, crear_poliza, crear_cliente_poliza
):
    crear_poliza(cliente=tomador)
    crear_poliza(cliente=tomador, asegurado=tomador)  # tomador y asegurado: cuenta una vez
    crear_poliza(asegurado=tomador)
    sin_polizas = crear_cliente_poliza()
    assert clientes.contar_polizas(tomador) == 3
    anotados = {c.pk: c.polizas for c in clientes.anotar_conteo_polizas(Cliente.objects.all())}
    assert anotados[tomador.pk] == 3
    assert anotados[sin_polizas.pk] == 0


def test_hu008_listado_de_clientes_con_conteo_real(tomador, crear_poliza):
    crear_poliza(cliente=tomador)
    pagina = clientes.listar_clientes(clientes.Filtros(q="Tomador Con"))
    assert [c.polizas for c in pagina.resultados] == [1]


def test_hu010_polizas_del_cliente_con_su_contrato(tomador, crear_poliza):
    vencida = crear_poliza(cliente=tomador, numero="VDA-1", inicio=-400, fin=-26)
    vigente = crear_poliza(asegurado=tomador, numero="VIG-1", inicio=-5, fin=300)
    filas = clientes.polizas_del_cliente(tomador)
    assert [f["id"] for f in filas] == [vigente.pk, vencida.pk]
    assert filas[0] == {
        "id": vigente.pk,
        "numero": "VIG-1",
        "ramo": "Autos/Vehículos · Livianos",
        "aseguradora": "Aseguradora Uno",
        "prima": vigente.prima_total,
        "estado": "Vigente",
    }
    assert filas[1]["estado"] == "Vencida"


def test_hu011_emitidas_y_vigentes(tomador, crear_poliza):
    crear_poliza(cliente=tomador, fin=100)
    crear_poliza(cliente=tomador, inicio=-400, fin=-1)
    crear_poliza(cliente=tomador, estado=Poliza.Estado.CANCELADA)
    assert clientes.contar_polizas_emitidas(tomador) == 3
    assert clientes.contar_polizas_vigentes(tomador) == 1


def test_hu011_ca2_documento_bloqueado_con_polizas_reales(usuario, crear_poliza):
    persona = Cliente.objects.create(
        tipo="Persona",
        tipo_documento="C.C.",
        documento="79.512.334",
        nombres="Alberto",
        apellidos="Prueba",
        telefono="+57 310 000 0001",
        estado="Cliente",
    )
    crear_poliza(cliente=persona)
    with pytest.raises(ReglaDeNegocio) as error:
        clientes.editar_cliente(usuario, persona.pk, {"documento": "1.010.555.201"})
    assert error.value.codigo == "documento_con_polizas"
    assert "1 póliza emitida" in error.value.mensaje


def test_hu011_ca4_no_inactiva_con_polizas_vigentes_reales(usuario, tomador, crear_poliza):
    crear_poliza(cliente=tomador, fin=10)
    crear_poliza(cliente=tomador, fin=200)
    with pytest.raises(ReglaDeNegocio) as error:
        clientes.cambiar_estado_cliente(usuario, tomador.pk, "Inactivo")
    assert error.value.mensaje == "No se puede inactivar el cliente: tiene 2 pólizas vigentes"


def test_hu011_ca4_con_polizas_vencidas_si_se_inactiva(usuario, tomador, crear_poliza):
    crear_poliza(cliente=tomador, inicio=-400, fin=-1)
    assert clientes.cambiar_estado_cliente(usuario, tomador.pk, "Inactivo").estado == "Inactivo"


def test_hu004_ca6_aseguradora_con_polizas_vigentes_no_se_inactiva(usuario, crear_poliza):
    poliza = crear_poliza(fin=30)
    assert catalogos.contar_polizas_vigentes(poliza.aseguradora) == 1
    with pytest.raises(ReglaDeNegocio) as error:
        catalogos.cambiar_estado(usuario, poliza.aseguradora_id, False)
    assert error.value.codigo == "aseguradora_con_polizas_vigentes"


def test_hu004_ca6_con_polizas_vencidas_si_se_inactiva(usuario, crear_poliza):
    poliza = crear_poliza(inicio=-400, fin=-1)
    assert catalogos.cambiar_estado(usuario, poliza.aseguradora_id, False).activa is False


def test_hu005_rn3_ramo_con_polizas_no_se_elimina(usuario, crear_poliza):
    poliza = crear_poliza(inicio=-400, fin=-1)
    assert catalogos.contar_polizas_del_ramo(poliza.ramo) == 1
    with pytest.raises(ReglaDeNegocio) as error:
        catalogos.eliminar_ramo(usuario, poliza.ramo_id)
    assert error.value.codigo == "ramo_con_polizas"


def test_hu007_sede_con_polizas_no_se_elimina(usuario, crear_poliza, crear_sede):
    crear_sede("Duitama")
    otra = crear_sede("Paipa")
    crear_poliza(sede=otra)
    crear_poliza(sede=otra)
    assert sedes.contar_polizas(otra) == 2
    with pytest.raises(ReglaDeNegocio) as error:
        sedes.eliminar_sede(usuario, otra.pk)
    assert error.value.codigo == "sede_con_polizas"
    assert error.value.mensaje == "La sede tiene 2 pólizas registradas: no se puede eliminar"


def test_hu007_sede_con_una_poliza_mensaje_singular(usuario, crear_poliza, crear_sede):
    crear_sede("Duitama")
    otra = crear_sede("Paipa")
    crear_poliza(sede=otra)
    with pytest.raises(ReglaDeNegocio, match="1 póliza registrada:"):
        sedes.eliminar_sede(usuario, otra.pk)


def test_hu010_polizas_del_cliente_segun_la_sede_del_usuario(
    tomador, crear_poliza, crear_sede, crear_usuario
):
    from apps.usuarios.models import Usuario

    tunja, duitama = crear_sede("Tunja"), crear_sede("Duitama")
    asesor = crear_usuario(correo="a.tunja@amerseguros.com", rol=Usuario.Rol.ASESOR, sede=tunja)
    de_tunja = crear_poliza(cliente=tomador, sede=tunja)
    crear_poliza(cliente=tomador, sede=duitama)
    assert [f["id"] for f in clientes.polizas_del_cliente(tomador, asesor)] == [de_tunja.pk]
    # El conteo de la ficha es del cliente, no del usuario: cuenta todas.
    assert clientes.contar_polizas(tomador) == 2


def test_hu010_endpoint_de_polizas_del_cliente(cliente_admin, tomador, crear_poliza):
    poliza = crear_poliza(cliente=tomador, numero="FICHA-1")
    r = cliente_admin.get(f"/api/clientes/{tomador.pk}/polizas")
    assert r.status_code == 200
    assert r.json()[0]["numero"] == "FICHA-1"
    assert r.json()[0]["id"] == poliza.pk
    assert cliente_admin.get(f"/api/clientes/{tomador.pk}").json()["polizas"] == 1
