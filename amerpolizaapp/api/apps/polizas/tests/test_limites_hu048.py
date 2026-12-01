"""HU-048: límites de entrada del API de pólizas, cobros y listados (datos inventados)."""

from datetime import date
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.core.limites import LIMITE_BUSQUEDA, MAXIMO_BYTES_BORRADOR, MENSAJE_ANIO
from apps.polizas import cobros
from apps.polizas.models import GestionCobro, PagoCobro
from apps.usuarios.models import Usuario

pytestmark = pytest.mark.usefixtures("hoy_fijo")


@pytest.fixture
def cobrador(crear_usuario):
    return crear_usuario(
        correo="cobros.hu048@amerseguros.com", nombre="Cobros Prueba", rol=Usuario.Rol.COBROS
    )


@pytest.fixture
def poliza(crear_poliza, usuario_asesor):
    return crear_poliza(inicio=0, fin=365, asesor=usuario_asesor)


# --- CA-9: fechas de pagos y gestiones ----------------------------------------------------------


@pytest.mark.parametrize("fecha", [date(1, 1, 1), date(1899, 12, 31)])
def test_hu048_ca9_pago_con_fecha_de_otro_siglo(poliza, cobrador, fecha):
    with pytest.raises(ValidationError) as error:
        cobros.registrar_pago(cobrador, poliza.pk, {"valor": Decimal("10"), "fecha": fecha})
    assert error.value.message_dict["fecha"] == [MENSAJE_ANIO]
    assert not PagoCobro.objects.exists()


def test_hu048_ca9_gestion_con_proximo_contacto_en_el_ano_9999(poliza, cobrador):
    datos = {
        "canal": "llamada",
        "resultado": "volver_a_llamar",
        "observacion": "Prueba",
        "proximo_contacto": date(9999, 1, 1),
    }
    with pytest.raises(ValidationError) as error:
        cobros.registrar_gestion(cobrador, poliza.pk, datos)
    assert error.value.message_dict["proximo_contacto"] == [MENSAJE_ANIO]
    assert not GestionCobro.objects.exists()


# --- CA-8: opciones cerradas en los esquemas ----------------------------------------------------


@pytest.mark.parametrize(
    ("ruta", "cuerpo", "campo"),
    [
        ("cobros", {"canal": "fax", "resultado": "no_contesta", "observacion": "x"}, "canal"),
        ("cobros", {"canal": "llamada", "resultado": "x" * 30, "observacion": "x"}, "resultado"),
        ("pagos", {"valor": "10", "medio": "cheque"}, "medio"),
    ],
)
def test_hu048_ca8_opciones_fuera_del_modelo_son_422(
    poliza, cobrador, cliente_de, ruta, cuerpo, campo
):
    respuesta = cliente_de(cobrador).post(f"/api/polizas/{poliza.pk}/{ruta}", cuerpo)
    assert respuesta.status_code == 422
    assert respuesta.json()["detalle"][0]["loc"][-1] == campo


def test_hu048_ca8_gestion_sin_canal_sigue_dando_el_mensaje_por_campo(poliza, cobrador, cliente_de):
    respuesta = cliente_de(cobrador).post(
        f"/api/polizas/{poliza.pk}/cobros", {"resultado": "no_contesta", "observacion": "x"}
    )
    assert respuesta.status_code == 422
    assert respuesta.json()["campo"] == "canal"


# --- CA-10: borrador, listas y búsqueda ---------------------------------------------------------


def test_hu048_ca10_borrador_demasiado_grande_es_422(cliente_admin):
    grande = {"riesgo": "x" * (MAXIMO_BYTES_BORRADOR + 1)}
    assert (
        cliente_admin.post("/api/polizas/borrador", {"datos": grande, "paso": 1}).status_code == 422
    )
    normal = {"riesgo": "Casa en Duitama", "numero": "AUT-1"}
    assert (
        cliente_admin.post("/api/polizas/borrador", {"datos": normal, "paso": 2}).status_code == 200
    )


@pytest.mark.parametrize(
    "ruta",
    [
        "/api/polizas",
        "/api/clientes",
        "/api/aseguradoras",
        "/api/ramos",
        "/api/sedes",
        "/api/vendedores",
        "/api/usuarios",
        "/api/parametros/coberturas",
        "/api/cobros/por-cobrar",
        "/api/cobros/recibos",
    ],
)
def test_hu048_ca10_busqueda_de_mas_de_100_caracteres_es_422(cliente_admin, ruta):
    largo = cliente_admin.get(ruta, {"q": "a" * (LIMITE_BUSQUEDA + 1)})
    assert largo.status_code == 422, ruta
    assert largo.json()["detalle"][0]["loc"] == ["query", "q"]
    assert cliente_admin.get(ruta, {"q": "a" * LIMITE_BUSQUEDA}).status_code == 200, ruta


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"numero_asegurados": 10**12},
        {"polizas_a_agrupar": 10**12},
        {"tipo_colectivo": "Otro"},
        {"prima_neta": "1000000000000"},
    ],
)
def test_hu048_ca8_emision_fuera_de_rango_es_422_del_esquema(cliente_admin, cuerpo):
    assert cliente_admin.post("/api/polizas", cuerpo).status_code == 422
