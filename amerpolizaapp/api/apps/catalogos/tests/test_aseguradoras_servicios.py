"""HU-004 — reglas de negocio de las aseguradoras (services.py)."""

from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.catalogos import services
from apps.catalogos.models import MENSAJE_PORCENTAJE, Aseguradora
from apps.catalogos.nit import MENSAJE_DV
from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora

from .conftest import datos_aseguradora, nit_con_dv

# --- CA-1 alta -----------------------------------------------------------------------------


def test_hu004_ca1_la_aseguradora_nueva_queda_activa_con_cero_ramos(crear_aseguradora):
    aseguradora = crear_aseguradora()

    assert aseguradora.activa is True
    assert aseguradora.ramos == 0
    assert aseguradora.nit == "900.111.222-" + aseguradora.nit[-1]


def test_hu004_ca1_registra_auditoria_y_bitacora(usuario_admin, crear_aseguradora):
    aseguradora = crear_aseguradora(nombre="Seguros Uno")

    assert aseguradora.creado_por == usuario_admin
    evento = Bitacora.objects.get(entidad="catalogos.Aseguradora")
    assert evento.accion == Bitacora.Accion.CREAR
    assert evento.entidad_id == str(aseguradora.pk)
    assert "Seguros Uno" in evento.resumen


def test_hu004_ca1_quita_espacios_sobrantes(crear_aseguradora):
    aseguradora = crear_aseguradora(nombre="  Seguros Uno  ")

    assert aseguradora.nombre == "Seguros Uno"


def test_hu004_rn1_guarda_el_nit_normalizado(crear_aseguradora):
    aseguradora = crear_aseguradora(nit="9001234568")

    assert aseguradora.nit == "900.123.456-8"


def test_hu004_rn1_rechaza_dv_incorrecto(crear_aseguradora):
    with pytest.raises(ValidationError) as error:
        crear_aseguradora(nit="900.123.456-7")

    assert error.value.message_dict == {"nit": [MENSAJE_DV]}


# --- CA-2 NIT único ------------------------------------------------------------------------


def test_hu004_ca2_rechaza_un_nit_ya_registrado(crear_aseguradora):
    crear_aseguradora(nit="900.123.456-8")

    with pytest.raises(ReglaDeNegocio) as error:
        crear_aseguradora(nombre="Otra", nit="900.123.456-8")

    assert error.value.codigo == "nit_duplicado"
    assert error.value.campo == "nit"
    assert error.value.mensaje == "Ya existe una aseguradora con este NIT"


def test_hu004_ca2_el_mismo_nit_escrito_sin_puntos_tambien_es_duplicado(crear_aseguradora):
    crear_aseguradora(nit="900.123.456-8")

    with pytest.raises(ReglaDeNegocio):
        crear_aseguradora(nombre="Otra", nit="9001234568")

    assert Aseguradora.objects.count() == 1


def test_hu004_ca2_editar_sin_cambiar_el_nit_no_es_duplicado(usuario_admin, crear_aseguradora):
    aseguradora = crear_aseguradora()

    editada = services.actualizar_aseguradora(
        usuario_admin, aseguradora.pk, datos_aseguradora(telefono="+57 601 999 9999")
    )

    assert editada.telefono == "+57 601 999 9999"


def test_hu004_ca2_editar_al_nit_de_otra_es_duplicado(usuario_admin, crear_aseguradora):
    crear_aseguradora(nombre="Primera", nit=nit_con_dv("800000001"))
    segunda = crear_aseguradora(nombre="Segunda", nit=nit_con_dv("800000002"))

    with pytest.raises(ReglaDeNegocio):
        services.actualizar_aseguradora(
            usuario_admin, segunda.pk, datos_aseguradora(nit=nit_con_dv("800000001"))
        )


# --- CA-3 obligatorios ---------------------------------------------------------------------


def test_hu004_ca3_sin_nit_es_obligatorio(crear_aseguradora):
    with pytest.raises(ValidationError) as error:
        crear_aseguradora(nit="   ")

    assert error.value.message_dict == {"nit": ["Este campo es obligatorio"]}


def test_hu004_ca3_sin_nombre_no_se_guarda(crear_aseguradora):
    with pytest.raises(ValidationError) as error:
        crear_aseguradora(nombre="  ")

    assert "nombre" in error.value.message_dict
    assert Aseguradora.objects.count() == 0


# --- CA-4 porcentajes ----------------------------------------------------------------------


@pytest.mark.parametrize("valor", ["0", "0.00", "19.5", "100", "100.00"])
def test_hu004_ca4_acepta_porcentajes_entre_0_y_100(crear_aseguradora, valor):
    aseguradora = crear_aseguradora(pct_retencion=Decimal(valor))

    assert aseguradora.pct_retencion == Decimal(valor)


@pytest.mark.parametrize(
    "campo", ["pct_iva", "pct_retencion", "pct_retencion_iva", "pct_retencion_ica"]
)
@pytest.mark.parametrize("valor", ["-0.01", "100.01", "150"])
def test_hu004_ca4_rechaza_porcentajes_fuera_de_rango(crear_aseguradora, campo, valor):
    with pytest.raises(ValidationError) as error:
        crear_aseguradora(**{campo: Decimal(valor)})

    assert error.value.message_dict[campo][0] == MENSAJE_PORCENTAJE


def test_hu004_rn2_rechaza_mas_de_dos_decimales(crear_aseguradora):
    with pytest.raises(ValidationError) as error:
        crear_aseguradora(pct_iva=Decimal("19.005"))

    assert "pct_iva" in error.value.message_dict


def test_hu004_rn2_los_porcentajes_se_guardan_como_decimal(crear_aseguradora):
    aseguradora = crear_aseguradora(pct_retencion_ica="0.97")
    aseguradora.refresh_from_db()

    assert isinstance(aseguradora.pct_retencion_ica, Decimal)
    assert aseguradora.pct_retencion_ica == Decimal("0.97")


# --- CA-5 búsqueda -------------------------------------------------------------------------


@pytest.fixture
def tres_aseguradoras(crear_aseguradora):
    crear_aseguradora(nombre="Allianz Seguros", nit="860.026.182-5")
    crear_aseguradora(nombre="HDI Seguros", nit="860.004.875-6")
    crear_aseguradora(nombre="Mapfre Generales", nit="891.700.037-9")


def _nombres(consulta):
    return [a.nombre for a in consulta]


@pytest.mark.parametrize(
    ("texto", "esperados"),
    [
        ("seguros", ["Allianz Seguros", "HDI Seguros"]),
        ("ALLIANZ", ["Allianz Seguros"]),
        ("891.700", ["Mapfre Generales"]),
        ("860026", ["Allianz Seguros"]),
        ("004875-6", ["HDI Seguros"]),
        ("  hdi  ", ["HDI Seguros"]),
        ("no existe", []),
        ("", ["Allianz Seguros", "HDI Seguros", "Mapfre Generales"]),
    ],
)
def test_hu004_ca5_busca_por_nombre_o_nit(usuario_admin, tres_aseguradoras, texto, esperados):
    assert _nombres(services.listar_aseguradoras(usuario_admin, q=texto)) == esperados


def test_hu004_rn3_el_filtro_activa_deja_fuera_las_inactivas(usuario_admin, tres_aseguradoras):
    hdi = Aseguradora.objects.get(nombre="HDI Seguros")
    services.cambiar_estado(usuario_admin, hdi.pk, False)

    activas = _nombres(services.listar_aseguradoras(usuario_admin, activa=True))
    inactivas = _nombres(services.listar_aseguradoras(usuario_admin, activa=False))
    todas = _nombres(services.listar_aseguradoras(usuario_admin))

    assert activas == ["Allianz Seguros", "Mapfre Generales"]
    assert inactivas == ["HDI Seguros"]
    assert len(todas) == 3  # el histórico la sigue viendo


# --- CA-6 inactivación ---------------------------------------------------------------------


def test_contar_polizas_vigentes_devuelve_cero_mientras_no_existan_polizas(crear_aseguradora):
    assert services.contar_polizas_vigentes(crear_aseguradora()) == 0


@pytest.mark.parametrize(
    ("vigentes", "texto"),
    [(1, "1 póliza vigente la referencia"), (3, "3 pólizas vigentes la referencian")],
)
def test_hu004_ca6_no_inactiva_con_polizas_vigentes(
    monkeypatch, usuario_admin, crear_aseguradora, vigentes, texto
):
    aseguradora = crear_aseguradora()
    monkeypatch.setattr(services, "contar_polizas_vigentes", lambda _a: vigentes)

    with pytest.raises(ReglaDeNegocio) as error:
        services.cambiar_estado(usuario_admin, aseguradora.pk, False)

    assert error.value.codigo == "aseguradora_con_polizas_vigentes"
    assert texto in error.value.mensaje
    aseguradora.refresh_from_db()
    assert aseguradora.activa is True


def test_hu004_ca6_activar_no_consulta_las_polizas(monkeypatch, usuario_admin, crear_aseguradora):
    aseguradora = crear_aseguradora()
    Aseguradora.objects.filter(pk=aseguradora.pk).update(activa=False)
    monkeypatch.setattr(services, "contar_polizas_vigentes", lambda _a: 5)

    assert services.cambiar_estado(usuario_admin, aseguradora.pk, True).activa is True


def test_hu004_ca6_inactiva_sin_polizas_y_deja_bitacora(usuario_admin, crear_aseguradora):
    aseguradora = crear_aseguradora()

    resultado = services.cambiar_estado(usuario_admin, aseguradora.pk, False)

    assert resultado.activa is False
    evento = Bitacora.objects.filter(accion=Bitacora.Accion.CAMBIAR_ESTADO).get()
    assert evento.datos == {"activa": False}


def test_cambiar_al_mismo_estado_no_escribe_bitacora(usuario_admin, crear_aseguradora):
    aseguradora = crear_aseguradora()

    services.cambiar_estado(usuario_admin, aseguradora.pk, True)

    assert not Bitacora.objects.filter(accion=Bitacora.Accion.CAMBIAR_ESTADO).exists()


def test_la_edicion_no_cambia_el_estado(usuario_admin, crear_aseguradora):
    aseguradora = crear_aseguradora()

    editada = services.actualizar_aseguradora(
        usuario_admin, aseguradora.pk, {**datos_aseguradora(), "activa": False}
    )

    assert editada.activa is True
    assert Bitacora.objects.filter(accion=Bitacora.Accion.EDITAR).count() == 1


def test_obtener_una_aseguradora_inexistente(usuario_admin, db):
    with pytest.raises(Aseguradora.DoesNotExist):
        services.obtener_aseguradora(usuario_admin, 999)


def test_el_modelo_normaliza_el_nit_en_full_clean(db):
    aseguradora = Aseguradora(nombre="X", nit="9001234568")
    aseguradora.full_clean()

    assert aseguradora.nit == "900.123.456-8"
    assert str(aseguradora) == "X"


def test_el_modelo_rechaza_un_nit_invalido_en_full_clean(db):
    with pytest.raises(ValidationError) as error:
        Aseguradora(nombre="X", nit="123").full_clean()

    assert "nit" in error.value.message_dict
