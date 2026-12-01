"""HU-045: cancelar una póliza vigente con motivo y observación (`apps.polizas.cancelacion`).

Datos ficticios.
"""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.cobros import services as por_cobrar
from apps.core.excepciones import AccesoNegado, ReglaDeNegocio
from apps.core.models import Bitacora
from apps.parametros.models import MotivoPoliza
from apps.parametros.usos import contar_usos
from apps.polizas import anexos, cancelacion, cobros, cuotas, renovacion, services
from apps.polizas.models import Poliza
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal
URL = "/api/polizas"


@pytest.fixture
def motivo(db):
    return MotivoPoliza.objects.create(nombre="Vendió el objeto ficticio", cancelacion=True)


@pytest.fixture
def poliza(crear_poliza, usuario_asesor):
    """Póliza en vigor del Asesor: Mensual de 12 cuotas de 100.000 que empezó hace 30 días."""
    nueva = crear_poliza(inicio=-30, fin=335, asesor=usuario_asesor)
    nueva.periodicidad = Poliza.Periodicidad.MENSUAL
    nueva.total_pagar = D("1200000")
    nueva.save()
    cuotas.sincronizar(nueva)
    return nueva


def datos(motivo, **extra):
    return {
        "fecha": HOY,
        "motivo_id": motivo.pk,
        "observacion": "El cliente vendió el vehículo",
        **extra,
    }


# --- D2: cancelar ---------------------------------------------------------------------------


def test_hu045_cancela_con_motivo_observacion_fecha_y_quien(usuario_admin, poliza, motivo):
    cancelada = cancelacion.cancelar(
        usuario_admin, poliza.pk, datos(motivo, fecha=HOY - timedelta(days=2))
    )

    cancelada.refresh_from_db()
    assert cancelada.estado == Poliza.Estado.CANCELADA
    assert cancelada.fecha_cancelacion == HOY - timedelta(days=2)
    assert cancelada.motivo_cancelacion == motivo
    assert cancelada.observacion_cancelacion == "El cliente vendió el vehículo"
    assert cancelada.cancelada_por == usuario_admin
    assert cancelada.cancelada_en is not None
    evento = Bitacora.objects.filter(entidad_id=str(poliza.pk)).first()
    assert evento.accion == Bitacora.Accion.CAMBIAR_ESTADO
    assert evento.resumen == f"Canceló la póliza: {motivo.nombre}"
    assert evento.datos["cambios"] == {"estado": {"antes": "Vigente", "despues": "Cancelada"}}
    assert evento.datos["observacion"] == "El cliente vendió el vehículo"
    assert cancelacion.datos_de(cancelada) == {
        "fecha": HOY - timedelta(days=2),
        "motivo": motivo.nombre,
        "observacion": "El cliente vendió el vehículo",
        "usuario": usuario_admin.nombre,
        "registrada_en": cancelada.cancelada_en,
        "importada": False,
    }


def test_hu045_la_fecha_por_omision_es_hoy(usuario_admin, poliza, motivo):
    cancelada = cancelacion.cancelar(usuario_admin, poliza.pk, datos(motivo, fecha=None))
    assert cancelada.fecha_cancelacion == HOY


@pytest.mark.parametrize(
    ("extra", "campo"),
    [
        ({"observacion": "   "}, "observacion"),
        ({"observacion": "x" * 1001}, "observacion"),
        ({"motivo_id": None}, "motivo_id"),
        ({"fecha": HOY + timedelta(days=1)}, "fecha"),
        ({"fecha": HOY - timedelta(days=31)}, "fecha"),
    ],
)
def test_hu045_datos_incompletos_o_fuera_de_rango_422(usuario_admin, poliza, motivo, extra, campo):
    with pytest.raises(ValidationError) as error:
        cancelacion.cancelar(usuario_admin, poliza.pk, datos(motivo, **extra))

    assert list(error.value.message_dict) == [campo]
    poliza.refresh_from_db()
    assert poliza.estado == Poliza.Estado.VIGENTE
    assert not Bitacora.objects.filter(entidad_id=str(poliza.pk)).exists()


def test_hu045_motivo_que_no_es_de_cancelacion_o_inactivo(usuario_admin, poliza, motivo):
    de_anexo = MotivoPoliza.objects.create(nombre="Prórroga ficticia", anexo=True)
    inactivo = MotivoPoliza.objects.create(nombre="Viejo ficticio", cancelacion=True, activo=False)

    for otro in (de_anexo, inactivo):
        with pytest.raises(ValidationError) as error:
            cancelacion.cancelar(usuario_admin, poliza.pk, datos(motivo, motivo_id=otro.pk))
        assert list(error.value.message_dict) == ["motivo_id"]


def test_hu045_si_la_poliza_aun_no_inicia_solo_se_cancela_con_fecha_de_hoy(
    usuario_admin, crear_poliza, motivo
):
    futura = crear_poliza(inicio=10, fin=375)
    with pytest.raises(ValidationError) as error:
        cancelacion.cancelar(usuario_admin, futura.pk, datos(motivo, fecha=HOY - timedelta(days=1)))
    assert error.value.message_dict["fecha"] == [cancelacion.MENSAJE_FECHA_NO_INICIADA]

    assert cancelacion.cancelar(usuario_admin, futura.pk, datos(motivo)).fecha_cancelacion == HOY


def test_hu045_la_fecha_puede_ser_el_dia_del_inicio(usuario_admin, poliza, motivo):
    inicio = poliza.fecha_inicio
    assert cancelacion.cancelar(usuario_admin, poliza.pk, datos(motivo, fecha=inicio)).pk


@pytest.mark.parametrize(
    ("estado", "fin", "mensaje"),
    [
        (Poliza.Estado.CANCELADA, 200, cancelacion.MENSAJE_CANCELADA),
        (Poliza.Estado.RENOVADA, 200, cancelacion.MENSAJE_RENOVADA),
        (Poliza.Estado.VIGENTE, -1, cancelacion.MENSAJE_VENCIDA),
    ],
)
def test_hu045_poliza_que_no_esta_en_vigor_409(
    usuario_admin, crear_poliza, motivo, estado, fin, mensaje
):
    otra = crear_poliza(inicio=-300, fin=fin, estado=estado)

    assert cancelacion.disponibilidad(otra, HOY) == cancelacion.Disponibilidad(False, mensaje)
    with pytest.raises(ReglaDeNegocio) as error:
        cancelacion.cancelar(usuario_admin, otra.pk, datos(motivo))
    assert (error.value.codigo, error.value.mensaje) == ("no_cancelable", mensaje)


def test_hu045_la_que_vence_hoy_todavia_se_cancela(usuario_admin, crear_poliza, motivo):
    hoy = crear_poliza(inicio=-365, fin=0)
    assert cancelacion.disponibilidad(hoy, HOY).disponible is True


def test_hu045_sin_permiso_no_cancela(usuario_asesor, poliza, motivo):
    with pytest.raises(AccesoNegado):
        cancelacion.cancelar(usuario_asesor, poliza.pk, datos(motivo))
    poliza.refresh_from_db()
    assert poliza.estado == Poliza.Estado.VIGENTE


# --- D5: efectos ----------------------------------------------------------------------------


def test_hu045_efectos_cuotas_pagos_renovacion_y_anexos(
    usuario_admin, poliza, motivo, crear_usuario
):
    cobrador = crear_usuario(correo="cobros.ficticio@amerseguros.com", rol=Usuario.Rol.COBROS)
    pago = cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("100000"), "fecha": HOY})
    assert por_cobrar.cuotas_por_cobrar(usuario_admin).filter(poliza=poliza).count() == 11

    cancelacion.cancelar(usuario_admin, poliza.pk, datos(motivo))
    poliza.refresh_from_db()

    assert por_cobrar.cuotas_por_cobrar(usuario_admin).filter(poliza=poliza).count() == 0
    assert poliza.cuotas.count() == 12  # no se borran: dejan de cobrarse
    assert not cuotas.se_cobra(poliza)
    pago.refresh_from_db()
    assert pago.aplicaciones.count() == 1
    assert renovacion.disponibilidad(poliza, HOY).disponible is False
    assert anexos.disponibilidad(poliza, HOY).motivo == anexos.MENSAJE_CANCELADA


def test_hu045_un_motivo_usado_no_se_elimina(usuario_admin, poliza, motivo):
    assert contar_usos(motivo) == 0
    cancelacion.cancelar(usuario_admin, poliza.pk, datos(motivo))
    assert contar_usos(motivo) == 1


def test_hu045_cancelada_importada_sin_datos(crear_poliza):
    importada = crear_poliza(estado=Poliza.Estado.CANCELADA)
    assert cancelacion.datos_de(importada)["importada"] is True
    assert cancelacion.datos_de(crear_poliza()) is None


# --- chip Canceladas ------------------------------------------------------------------------


def test_hu045_chip_canceladas(usuario_admin, crear_poliza):
    vigente = crear_poliza()
    cancelada = crear_poliza(estado=Poliza.Estado.CANCELADA)

    pagina = services.listar_polizas(usuario_admin, services.Filtros(estado="cancelada"))

    assert [f["id"] for f in pagina.resultados] == [cancelada.pk]
    assert pagina.conteos["cancelada"] == 1
    assert pagina.conteos["todas"] == 2
    assert vigente.pk not in [f["id"] for f in pagina.resultados]


# --- API ------------------------------------------------------------------------------------


def test_hu045_post_cancelar_responde_el_detalle(cliente_admin, poliza, motivo):
    detalle = cliente_admin.get(f"{URL}/{poliza.pk}").json()
    assert detalle["cancelar"] == {"disponible": True, "motivo": ""}
    assert detalle["puede_cancelar"] is True
    assert detalle["cancelacion"] is None

    r = cliente_admin.post(
        f"{URL}/{poliza.pk}/cancelar",
        {"motivo_id": motivo.pk, "observacion": "Vendió el vehículo", "fecha": HOY.isoformat()},
    )

    assert r.status_code == 200, r.content
    cuerpo = r.json()
    assert cuerpo["estado"] == "Cancelada"
    assert cuerpo["estado_vigencia"] == "Cancelada"
    assert cuerpo["cancelar"] == {"disponible": False, "motivo": cancelacion.MENSAJE_CANCELADA}
    assert cuerpo["cancelacion"]["motivo"] == motivo.nombre
    assert cuerpo["cancelacion"]["observacion"] == "Vendió el vehículo"
    assert cuerpo["cancelacion"]["usuario"] == "Laura Gómez"
    assert cuerpo["cancelacion"]["fecha"] == HOY.isoformat()
    historial = cliente_admin.get(f"{URL}/{poliza.pk}/historial").json()
    assert historial[0]["tipo"] == "estado"
    assert historial[0]["cambios"] == [
        {"campo": "estado", "antes": "Vigente", "despues": "Cancelada"}
    ]
    conteos = cliente_admin.get(f"{URL}/resumen").json()
    assert conteos["cancelada"] == 1

    otra = cliente_admin.post(
        f"{URL}/{poliza.pk}/cancelar", {"motivo_id": motivo.pk, "observacion": "Otra vez"}
    )
    assert otra.status_code == 409
    assert otra.json()["codigo"] == "no_cancelable"


def test_hu045_post_cancelar_sin_observacion_422(cliente_admin, poliza, motivo):
    r = cliente_admin.post(f"{URL}/{poliza.pk}/cancelar", {"motivo_id": motivo.pk})

    assert r.status_code == 422
    assert r.json()["campo"] == "observacion"


def test_hu045_solo_el_administrador_cancela(
    cliente_asesor, cliente_de, crear_usuario, poliza, motivo
):
    nota = {"motivo_id": motivo.pk, "observacion": "Sin permiso"}
    cobros_ = crear_usuario(correo="cobros2.ficticio@amerseguros.com", rol=Usuario.Rol.COBROS)
    recepcion = crear_usuario(
        correo="recepcion.ficticia@amerseguros.com", rol=Usuario.Rol.RECEPCION
    )

    # El Asesor es el dueño de la póliza y aun así no la cancela.
    assert cliente_asesor.get(f"{URL}/{poliza.pk}").json()["puede_cancelar"] is False
    for cliente in (cliente_asesor, cliente_de(cobros_), cliente_de(recepcion)):
        assert cliente.post(f"{URL}/{poliza.pk}/cancelar", nota).status_code == 403
    poliza.refresh_from_db()
    assert poliza.estado == Poliza.Estado.VIGENTE
