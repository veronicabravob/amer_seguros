"""HU-053: número de radicado y observación de la gestión del siniestro."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.core.excepciones import AccesoNegado
from apps.core.models import Bitacora
from apps.parametros.models import EstadoSiniestro
from apps.polizas import historial, siniestros
from apps.polizas.models import EdicionSiniestro, Siniestro
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal


@pytest.fixture
def estados(db):
    datos = [("Solicitado", "#1466D6"), ("En proceso", "#C77A05")]
    return {n: EstadoSiniestro.objects.create(nombre=n, color=c) for n, c in datos}


@pytest.fixture
def poliza(crear_poliza, usuario_admin):
    return crear_poliza(asesor=usuario_admin)


def datos(**extra):
    return {
        "fecha_ocurrencia": HOY - timedelta(days=2),
        "descripcion": "Choque en la vía",
        "valor_reclamado": D("3500000"),
        **extra,
    }


@pytest.fixture
def siniestro(poliza, estados, usuario_admin):
    return siniestros.registrar(usuario_admin, poliza.pk, datos())


# --- CA-1: registro --------------------------------------------------------------------------


def test_hu053_ca1_el_radicado_es_opcional_al_registrar(siniestro):
    assert (siniestro.numero_radicado, siniestro.observacion) == ("", "")


def test_hu053_ca1_registrar_con_radicado_y_observacion(poliza, estados, usuario_admin):
    s = siniestros.registrar(
        usuario_admin,
        poliza.pk,
        datos(numero_radicado="  RAD-2026   0042 ", observacion="  Se envió la denuncia.\n"),
    )

    assert s.numero_radicado == "RAD-2026 0042"
    assert s.observacion == "Se envió la denuncia."
    assert not EdicionSiniestro.objects.exists()  # el registro ya queda en la actividad


# --- CA-2: actualizar la gestión -------------------------------------------------------------


def test_hu053_ca2_actualiza_radicado_y_observacion_con_traza(siniestro, usuario_admin, poliza):
    siniestros.actualizar_gestion(
        usuario_admin, siniestro.pk, {"numero_radicado": "RAD-77", "observacion": "Perito asignado"}
    )

    siniestro.refresh_from_db()
    assert (siniestro.numero_radicado, siniestro.observacion) == ("RAD-77", "Perito asignado")
    ediciones = {e.campo: (e.antes, e.despues, e.creado_por) for e in siniestro.ediciones.all()}
    assert ediciones == {
        "numero_radicado": ("", "RAD-77", usuario_admin),
        "observacion": ("", "Perito asignado", usuario_admin),
    }
    evento = Bitacora.objects.filter(entidad_id=str(poliza.pk), accion=Bitacora.Accion.EDITAR).get()
    assert evento.resumen == ("Siniestro N.º 1: actualizó número de radicado y observación")
    assert evento.datos["cambios"] == {
        "Número de radicado": {"antes": "", "despues": "RAD-77"},
        "Observación": {"antes": "", "despues": "Perito asignado"},
    }


def test_hu053_ca2_reescribir_la_observacion_conserva_la_anterior(siniestro, usuario_admin):
    siniestros.actualizar_gestion(usuario_admin, siniestro.pk, {"observacion": "Primera nota"})
    siniestros.actualizar_gestion(usuario_admin, siniestro.pk, {"observacion": "Segunda nota"})

    ediciones = list(siniestro.ediciones.order_by("id").values_list("antes", "despues"))
    assert ediciones == [("", "Primera nota"), ("Primera nota", "Segunda nota")]


def test_hu053_ca2_solo_cambia_lo_que_viene_y_sin_cambios_no_escribe(siniestro, usuario_admin):
    siniestros.actualizar_gestion(usuario_admin, siniestro.pk, {"numero_radicado": "RAD-1"})
    siniestros.actualizar_gestion(
        usuario_admin, siniestro.pk, {"numero_radicado": " RAD-1 ", "observacion": None}
    )

    siniestro.refresh_from_db()
    assert (siniestro.numero_radicado, siniestro.observacion) == ("RAD-1", "")
    assert siniestro.ediciones.count() == 1
    assert Bitacora.objects.filter(accion=Bitacora.Accion.EDITAR).count() == 1


def test_hu053_ca2_vaciar_el_radicado_queda_en_la_traza(siniestro, usuario_admin):
    siniestros.actualizar_gestion(usuario_admin, siniestro.pk, {"numero_radicado": "RAD-1"})
    siniestros.actualizar_gestion(usuario_admin, siniestro.pk, {"numero_radicado": ""})

    siniestro.refresh_from_db()
    assert siniestro.numero_radicado == ""
    assert siniestro.ediciones.first().antes == "RAD-1"


@pytest.mark.parametrize(
    ("cambio", "campo"),
    [
        ({"numero_radicado": "R" * 41}, "numero_radicado"),
        ({"observacion": "x" * 2001}, "observacion"),
    ],
)
def test_hu053_ca3_limites(siniestro, usuario_admin, cambio, campo):
    with pytest.raises(ValidationError) as error:
        siniestros.actualizar_gestion(usuario_admin, siniestro.pk, cambio)

    assert campo in error.value.message_dict
    assert not EdicionSiniestro.objects.exists()


def test_hu053_ca4_permisos(crear_poliza, estados, usuario, usuario_asesor, crear_usuario):
    ajena = crear_poliza(asesor=usuario)
    s = siniestros.registrar(usuario, ajena.pk, datos())
    # HU-049: el Asesor comercial sólo consulta; un perfil desconocido no tiene permisos.
    sin_rol = crear_usuario(correo="recepcion@amerseguros.com", rol="Recepción")

    for quien in (usuario_asesor, sin_rol):
        with pytest.raises(AccesoNegado):
            siniestros.actualizar_gestion(quien, s.pk, {"observacion": "No debería"})
    assert Siniestro.objects.get(pk=s.pk).observacion == ""


def test_hu053_la_traza_no_se_edita(siniestro, usuario_admin):
    siniestros.actualizar_gestion(usuario_admin, siniestro.pk, {"observacion": "Nota"})
    edicion = siniestro.ediciones.get()

    edicion.despues = "Cambiada"
    with pytest.raises(ValidationError):
        edicion.save()


def test_hu053_el_historial_de_la_poliza_muestra_el_cambio(siniestro, usuario_admin, poliza):
    siniestros.actualizar_gestion(usuario_admin, siniestro.pk, {"numero_radicado": "RAD-9"})

    entrada = historial.historial(usuario_admin, poliza.pk)[0]
    assert entrada["etiqueta"] == "Siniestro"
    assert entrada["cambios"] == [{"campo": "Número de radicado", "antes": "", "despues": "RAD-9"}]


# --- API -------------------------------------------------------------------------------------


def test_hu053_endpoints(poliza, estados, cliente_admin):
    url = f"/api/polizas/{poliza.pk}/siniestros"
    r = cliente_admin.post(
        url,
        {**datos(), "fecha_ocurrencia": str(HOY - timedelta(days=1)), "numero_radicado": "RAD-1"},
        content_type="application/json",
    )
    assert r.status_code == 201, r.content
    creado = r.json()
    assert (creado["numero_radicado"], creado["observacion"], creado["ediciones"]) == (
        "RAD-1",
        "",
        [],
    )

    r = cliente_admin.patch(
        f"/api/siniestros/{creado['id']}",
        {"observacion": "Aseguradora pidió fotos"},
        content_type="application/json",
    )
    assert r.status_code == 200, r.content
    cuerpo = r.json()
    assert cuerpo["numero_radicado"] == "RAD-1"
    assert cuerpo["observacion"] == "Aseguradora pidió fotos"
    edicion = cuerpo["ediciones"][0]
    assert edicion["campo"] == "observacion"
    assert edicion["campo_texto"] == "Observación"
    assert (edicion["antes"], edicion["despues"]) == ("", "Aseguradora pidió fotos")
    assert edicion["usuario"] == "Laura Gómez"

    lista = cliente_admin.get(url).json()
    assert lista[0]["ediciones"][0]["despues"] == "Aseguradora pidió fotos"

    r = cliente_admin.patch(
        f"/api/siniestros/{creado['id']}",
        {"numero_radicado": "R" * 41},
        content_type="application/json",
    )
    assert r.status_code == 422


def test_hu053_endpoint_permisos(siniestro, cliente_de, crear_usuario):
    asesor = cliente_de(crear_usuario(correo="comercial@amerseguros.com", rol=Usuario.Rol.ASESOR))

    r = asesor.patch(
        f"/api/siniestros/{siniestro.pk}", {"observacion": "x"}, content_type="application/json"
    )

    assert r.status_code == 403
    assert not EdicionSiniestro.objects.exists()
