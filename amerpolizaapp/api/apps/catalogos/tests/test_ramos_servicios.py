"""HU-005 — reglas de negocio de los ramos (services.py)."""

from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from apps.catalogos import services
from apps.catalogos.models import MENSAJE_PORCENTAJE, ComisionRamo, Ramo
from apps.catalogos.tests.lineas import Linea, linea
from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora

from .conftest import nit_con_dv

AUTOS = Linea.AUTOS


@pytest.fixture
def axa(crear_aseguradora):
    return crear_aseguradora(nombre="AXA Colpatria Seguros", nit=nit_con_dv("860002184"))


@pytest.fixture
def hdi(crear_aseguradora):
    return crear_aseguradora(nombre="HDI Seguros", nit=nit_con_dv("860004875"))


@pytest.fixture
def crear_ramo(usuario_admin):
    def _crear(subramo="Livianos", principal=AUTOS, comisiones=(), **extra):
        datos = {"ramo_principal": principal, "subramo": subramo, "comisiones": list(comisiones)}
        datos.update(extra)
        return services.crear_ramo(usuario_admin, datos)

    return _crear


def comision(aseguradora, pct="15.00", gastos="45000"):
    return {
        "aseguradora_id": aseguradora.pk,
        "pct": Decimal(pct),
        "gastos_defecto": Decimal(gastos),
    }


# --- CA-1 alta ----------------------------------------------------------------------------


def test_hu005_ca1_crea_ramo_activo_con_ramo_principal_y_subramo(usuario_admin, crear_ramo):
    ramo = crear_ramo(subramo="  Livianos  ")

    assert ramo.activo is True
    assert ramo.ramo_principal.nombre == "Autos/Vehículos"
    assert ramo.subramo == "Livianos"
    assert ramo.creado_por == usuario_admin
    assert ramo.creado_en is not None
    assert Bitacora.objects.filter(entidad="catalogos.Ramo", accion="crear").count() == 1


def test_hu005_ca1_ramo_sin_aseguradoras_es_valido(crear_ramo):
    ramo = crear_ramo()

    assert list(ramo.comisiones.all()) == []


def test_hu005_ca1_ramo_principal_fuera_de_la_lista(crear_ramo):
    with pytest.raises(ValidationError) as error:
        crear_ramo(principal="Mascotas")

    assert "ramo_principal" in error.value.message_dict


def test_hu005_ca1_subramo_obligatorio(crear_ramo):
    with pytest.raises(ValidationError) as error:
        crear_ramo(subramo="   ")

    assert "subramo" in error.value.message_dict


def test_hu005_ca4_guarda_las_marcas(crear_ramo):
    ramo = crear_ramo(calcular_iva_gastos=True, mostrar_mapa_oportunidad=False)
    ramo.refresh_from_db()

    assert ramo.calcular_iva_gastos is True
    assert ramo.mostrar_mapa_oportunidad is False


def test_hu005_ca4_por_defecto_sin_iva_y_en_el_mapa(crear_ramo):
    ramo = crear_ramo()

    assert ramo.calcular_iva_gastos is False
    assert ramo.mostrar_mapa_oportunidad is True


# --- CA-2 comisión por aseguradora ---------------------------------------------------------


def test_hu005_ca2_dos_aseguradoras_con_porcentajes_distintos(crear_ramo, axa, hdi):
    ramo = crear_ramo(comisiones=[comision(axa, "15.00"), comision(hdi, "20.50")])

    assert services.comision_aplicable(ramo, axa) == Decimal("15.00")
    assert services.comision_aplicable(ramo, hdi) == Decimal("20.50")
    assert [c.aseguradora for c in ramo.comisiones.all()] == [axa, hdi]


def test_hu005_comision_aplicable_es_none_si_la_aseguradora_no_esta_asociada(crear_ramo, axa, hdi):
    ramo = crear_ramo(comisiones=[comision(axa)])

    assert services.comision_aplicable(ramo, hdi) is None


def test_hu005_ca2_aseguradora_repetida(crear_ramo, axa):
    with pytest.raises(ReglaDeNegocio) as error:
        crear_ramo(comisiones=[comision(axa), comision(axa, "20")])

    assert error.value.codigo == "aseguradora_repetida"
    assert Ramo.objects.count() == 0  # la transacción se deshace


@pytest.mark.parametrize("pct", ["-1", "100.01", "250"])
def test_hu005_rn2_comision_fuera_de_rango(crear_ramo, axa, pct):
    with pytest.raises(ValidationError) as error:
        crear_ramo(comisiones=[comision(axa, pct)])

    assert error.value.message_dict == {"comisiones": [MENSAJE_PORCENTAJE]}
    assert Ramo.objects.count() == 0


def test_hu005_rn2_gastos_negativos(crear_ramo, axa):
    with pytest.raises(ValidationError) as error:
        crear_ramo(comisiones=[comision(axa, gastos="-1")])

    assert error.value.message_dict == {"comisiones": ["Los gastos no pueden ser negativos"]}


def test_hu005_aseguradora_inexistente(crear_ramo):
    with pytest.raises(ValidationError) as error:
        crear_ramo(comisiones=[{"aseguradora_id": 999, "pct": Decimal("10")}])

    assert error.value.message_dict == {"comisiones": ["La aseguradora seleccionada no existe"]}


def test_hu005_no_asocia_una_aseguradora_inactiva(usuario_admin, crear_ramo, axa):
    services.cambiar_estado(usuario_admin, axa.pk, False)

    with pytest.raises(ValidationError) as error:
        crear_ramo(comisiones=[comision(axa)])

    assert "está inactiva" in error.value.message_dict["comisiones"][0]


def test_hu005_conserva_una_aseguradora_que_se_inactivo_despues(
    usuario_admin, crear_ramo, axa, hdi
):
    ramo = crear_ramo(comisiones=[comision(axa), comision(hdi)])
    services.cambiar_estado(usuario_admin, axa.pk, False)

    editado = services.actualizar_ramo(
        usuario_admin,
        ramo.pk,
        {"ramo_principal": AUTOS, "subramo": "Livianos", "comisiones": [comision(axa, "9")]},
    )

    assert services.comision_aplicable(editado, axa) == Decimal("9.00")


# --- CA-3 combinación única ----------------------------------------------------------------


def test_hu005_ca3_combinacion_repetida(crear_ramo):
    crear_ramo(subramo="Livianos")

    with pytest.raises(ReglaDeNegocio) as error:
        crear_ramo(subramo="  LIVIANOS ")

    assert error.value.codigo == "ramo_duplicado"
    assert error.value.mensaje == "Ya existe un ramo con este ramo principal y subramo"
    assert error.value.campo == "subramo"


def test_hu005_ca3_mismo_subramo_en_otro_ramo_principal_si_se_permite(crear_ramo):
    crear_ramo(subramo="General", principal=Linea.AUTOS)

    otro = crear_ramo(subramo="General", principal=Linea.RESPONSABILIDAD_CIVIL)

    assert otro.pk is not None


def test_hu005_ca3_la_base_tambien_lo_impide(crear_ramo):
    crear_ramo(subramo="Livianos")

    with pytest.raises(IntegrityError):
        Ramo.objects.create(ramo_principal=linea(AUTOS), subramo="livianos")


def test_hu005_ca3_editar_sin_cambiar_la_combinacion(usuario_admin, crear_ramo):
    ramo = crear_ramo()

    editado = services.actualizar_ramo(
        usuario_admin,
        ramo.pk,
        {"ramo_principal": AUTOS, "subramo": "Livianos", "calcular_iva_gastos": True},
    )

    assert editado.calcular_iva_gastos is True


# --- edición ---------------------------------------------------------------------------------


def test_editar_reemplaza_las_comisiones_y_su_orden(usuario_admin, crear_ramo, axa, hdi):
    ramo = crear_ramo(comisiones=[comision(axa, "15")])

    editado = services.actualizar_ramo(
        usuario_admin,
        ramo.pk,
        {
            "ramo_principal": AUTOS,
            "subramo": "Livianos",
            "activo": False,  # se ignora: el estado va por su propio servicio
            "comisiones": [comision(hdi, "22"), comision(axa, "17")],
        },
    )

    assert [(c.aseguradora, c.pct) for c in editado.comisiones.all()] == [
        (hdi, Decimal("22.00")),
        (axa, Decimal("17.00")),
    ]
    assert editado.activo is True
    assert ComisionRamo.objects.count() == 2
    assert Bitacora.objects.filter(entidad="catalogos.Ramo", accion="editar").count() == 1


# --- CA-5 búsqueda ---------------------------------------------------------------------------


@pytest.fixture
def ramos_de_busqueda(crear_ramo, axa, hdi):
    crear_ramo(subramo="Livianos", comisiones=[comision(axa)])
    crear_ramo(subramo="Pesados", comisiones=[comision(hdi), comision(axa)])
    crear_ramo(subramo="Seriedad", principal=Linea.CUMPLIMIENTO)


def _subramos(consulta):
    return [r.subramo for r in consulta]


@pytest.mark.parametrize(
    ("texto", "esperados"),
    [
        ("pesa", ["Pesados"]),
        ("cumplimiento", ["Seriedad"]),
        ("hdi", ["Pesados"]),
        ("AXA", ["Livianos", "Pesados"]),
        ("seguros", ["Livianos", "Pesados"]),  # coincide por dos aseguradoras: sale una vez
        ("nada", []),
        (None, ["Livianos", "Pesados", "Seriedad"]),
    ],
)
def test_hu005_ca5_busca_por_ramo_o_aseguradora(usuario_admin, ramos_de_busqueda, texto, esperados):
    assert _subramos(services.listar_ramos(usuario_admin, q=texto)) == esperados


def test_hu005_filtra_por_activo(usuario_admin, ramos_de_busqueda):
    seriedad = Ramo.objects.get(subramo="Seriedad")
    services.cambiar_estado_ramo(usuario_admin, seriedad.pk, False)

    assert _subramos(services.listar_ramos(usuario_admin, activo=True)) == ["Livianos", "Pesados"]
    assert _subramos(services.listar_ramos(usuario_admin, activo=False)) == ["Seriedad"]


# --- RN-3 inactivación y eliminación ---------------------------------------------------------


def test_contar_polizas_del_ramo_es_cero_mientras_no_existan_polizas(crear_ramo):
    assert services.contar_polizas_del_ramo(crear_ramo()) == 0


def test_hu005_rn3_inactivar_deja_bitacora(usuario_admin, crear_ramo):
    ramo = crear_ramo()

    resultado = services.cambiar_estado_ramo(usuario_admin, ramo.pk, False)
    services.cambiar_estado_ramo(usuario_admin, ramo.pk, False)  # mismo estado: sin evento

    assert resultado.activo is False
    assert Bitacora.objects.filter(accion=Bitacora.Accion.CAMBIAR_ESTADO).count() == 1


@pytest.mark.parametrize(
    ("polizas", "texto"), [(1, "tiene 1 póliza asociada"), (4, "tiene 4 pólizas asociadas")]
)
def test_hu005_rn3_no_elimina_un_ramo_con_polizas(
    monkeypatch, usuario_admin, crear_ramo, polizas, texto
):
    ramo = crear_ramo()
    monkeypatch.setattr(services, "contar_polizas_del_ramo", lambda _r: polizas)

    with pytest.raises(ReglaDeNegocio) as error:
        services.eliminar_ramo(usuario_admin, ramo.pk)

    assert error.value.codigo == "ramo_con_polizas"
    assert texto in error.value.mensaje
    assert "Inactívalo" in error.value.mensaje
    assert Ramo.objects.filter(pk=ramo.pk).exists()


def test_hu005_rn3_elimina_un_ramo_sin_polizas_con_sus_comisiones(usuario_admin, crear_ramo, axa):
    ramo = crear_ramo(comisiones=[comision(axa)])

    services.eliminar_ramo(usuario_admin, ramo.pk)

    assert not Ramo.objects.exists()
    assert not ComisionRamo.objects.exists()
    evento = Bitacora.objects.get(accion=Bitacora.Accion.ELIMINAR)
    assert evento.entidad_id == str(ramo.pk)


# --- conteo de ramos en aseguradoras (D9) ----------------------------------------------------


def test_el_listado_de_aseguradoras_cuenta_sus_ramos(usuario_admin, crear_ramo, axa, hdi):
    crear_ramo(subramo="Livianos", comisiones=[comision(axa)])
    crear_ramo(subramo="Pesados", comisiones=[comision(axa), comision(hdi)])

    conteos = {a.nombre: a.ramos for a in services.listar_aseguradoras(usuario_admin)}

    assert conteos == {"AXA Colpatria Seguros": 2, "HDI Seguros": 1}


def test_representaciones_de_texto(crear_ramo, axa):
    ramo = crear_ramo(comisiones=[comision(axa, "15")])

    assert str(ramo) == "Autos/Vehículos · Livianos"
    esperado = "Autos/Vehículos · Livianos · AXA Colpatria Seguros · 15.00%"
    assert str(ramo.comisiones.get()) == esperado
