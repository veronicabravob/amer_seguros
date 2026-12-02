"""HU-030: siniestros e historial de la póliza (apps.polizas.siniestros e historial)."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.core.excepciones import AccesoNegado, ReglaDeNegocio
from apps.core.models import Bitacora
from apps.core.services import registrar_evento
from apps.parametros.models import EstadoSiniestro
from apps.parametros.usos import contar_usos
from apps.polizas import historial, services, siniestros
from apps.polizas.models import CambioEstadoSiniestro, Poliza, Siniestro
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal


@pytest.fixture
def estados(db):
    datos = [("Solicitado", "#1466D6"), ("En proceso", "#C77A05"), ("Objetado", "#DC2F3B")]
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


# --- CA-1 ------------------------------------------------------------------------------------


def test_hu030_ca1_queda_solicitado_con_consecutivo(poliza, estados, usuario_admin):
    s1 = siniestros.registrar(usuario_admin, poliza.pk, datos())
    s2 = siniestros.registrar(usuario_admin, poliza.pk, datos())

    assert (s1.numero, s2.numero) == (1, 2)
    assert s1.estado == estados["Solicitado"]
    assert not s1.fuera_de_vigencia
    assert services.contadores(poliza)["siniestros"] == 2
    traza = s1.cambios.get()
    assert (traza.estado_anterior, traza.estado_nuevo) == (None, estados["Solicitado"])
    evento = Bitacora.objects.filter(entidad_id=str(poliza.pk)).first()
    assert evento.resumen == "Registró el siniestro N.º 2 (Solicitado)"
    assert evento.datos["tipo"] == "siniestro"


def test_hu030_ca1_sin_estado_inicial_en_el_catalogo(poliza, usuario_admin):
    EstadoSiniestro.objects.create(nombre="Solicitado", color="#000000", activo=False)
    with pytest.raises(ReglaDeNegocio) as error:
        siniestros.registrar(usuario_admin, poliza.pk, datos())
    assert error.value.codigo == "sin_estado_inicial"


@pytest.mark.parametrize(
    ("extra", "campo"),
    [
        ({"fecha_ocurrencia": None}, "fecha_ocurrencia"),
        ({"fecha_ocurrencia": HOY + timedelta(days=1)}, "fecha_ocurrencia"),
        ({"descripcion": "  "}, "descripcion"),
        ({"valor_reclamado": D("0")}, "valor_reclamado"),
        ({"valor_reclamado": None}, "valor_reclamado"),
    ],
)
def test_hu030_datos_no_validos(poliza, estados, usuario_admin, extra, campo):
    with pytest.raises(ValidationError) as error:
        siniestros.registrar(usuario_admin, poliza.pk, datos(**extra))
    assert campo in error.value.message_dict


# --- CA-3 ------------------------------------------------------------------------------------


def test_hu030_ca3_fuera_de_vigencia_exige_confirmacion(crear_poliza, estados, usuario_admin):
    poliza = crear_poliza(asesor=usuario_admin, inicio=-10, fin=200)
    antes = poliza.fecha_inicio - timedelta(days=1)

    with pytest.raises(ReglaDeNegocio) as error:
        siniestros.registrar(usuario_admin, poliza.pk, datos(fecha_ocurrencia=antes))
    assert error.value.codigo == "fuera_de_vigencia"
    assert error.value.campo == "fecha_ocurrencia"
    assert "fuera de la vigencia" in error.value.mensaje
    assert not Siniestro.objects.exists()

    s = siniestros.registrar(
        usuario_admin, poliza.pk, datos(fecha_ocurrencia=antes, confirmar_fuera_de_vigencia=True)
    )
    assert s.fuera_de_vigencia


def test_hu030_ca3_bordes_de_la_vigencia(crear_poliza, estados, usuario_admin):
    poliza = crear_poliza(asesor=usuario_admin, inicio=-10, fin=200)
    s = siniestros.registrar(usuario_admin, poliza.pk, datos(fecha_ocurrencia=poliza.fecha_inicio))
    assert not s.fuera_de_vigencia


# --- CA-2 / RN-1 / RN-3 ----------------------------------------------------------------------


def test_hu030_ca2_cambio_de_estado_con_traza(poliza, estados, usuario_admin):
    s = siniestros.registrar(usuario_admin, poliza.pk, datos())

    siniestros.cambiar_estado(usuario_admin, s.pk, estados["En proceso"].pk)

    s.refresh_from_db()
    assert s.estado == estados["En proceso"]
    ultimo = s.cambios.order_by("-id").first()
    assert (ultimo.estado_anterior, ultimo.estado_nuevo) == (
        estados["Solicitado"],
        estados["En proceso"],
    )
    assert ultimo.creado_por == usuario_admin and ultimo.creado_en is not None
    evento = Bitacora.objects.filter(entidad_id=str(poliza.pk)).first()
    assert evento.resumen == "Siniestro N.º 1: Solicitado → En proceso"
    assert evento.accion == Bitacora.Accion.CAMBIAR_ESTADO


def test_hu030_rn3_estado_inactivo_mismo_o_inexistente(poliza, estados, usuario_admin):
    s = siniestros.registrar(usuario_admin, poliza.pk, datos())
    inactivo = EstadoSiniestro.objects.create(nombre="Archivado", color="#777777", activo=False)

    for estado_id in (inactivo.pk, 999999, None):
        with pytest.raises(ValidationError):
            siniestros.cambiar_estado(usuario_admin, s.pk, estado_id)
    with pytest.raises(ReglaDeNegocio) as error:
        siniestros.cambiar_estado(usuario_admin, s.pk, estados["Solicitado"].pk)
    assert error.value.codigo == "mismo_estado"


def test_hu030_rn1_la_traza_no_se_edita(poliza, estados, usuario_admin):
    s = siniestros.registrar(usuario_admin, poliza.pk, datos())
    traza = s.cambios.get()
    traza.estado_nuevo = estados["Objetado"]
    with pytest.raises(ValidationError):
        traza.save()
    with pytest.raises(ValidationError):
        traza.delete()


def test_hu006_rn3_estado_usado_cuenta_como_uso(poliza, estados, usuario_admin):
    assert contar_usos(estados["Solicitado"]) == 0
    siniestros.registrar(usuario_admin, poliza.pk, datos())
    assert contar_usos(estados["Solicitado"]) == 1


def test_hu030_d4_permisos(
    crear_poliza, estados, usuario_asesor, usuario, crear_usuario, asesor_con_propias
):
    """Alcance «Propias» con la matriz previa a HU-049 (hoy el asesor no registra siniestros)."""
    ajena = crear_poliza(asesor=usuario)
    propia = crear_poliza(asesor=usuario_asesor)
    s = siniestros.registrar(usuario, ajena.pk, datos())

    with pytest.raises(AccesoNegado):
        siniestros.registrar(usuario_asesor, ajena.pk, datos())
    with pytest.raises(AccesoNegado):
        siniestros.cambiar_estado(usuario_asesor, s.pk, estados["En proceso"].pk)
    assert siniestros.registrar(usuario_asesor, propia.pk, datos()).numero == 1


def test_hu049_el_asesor_no_registra_y_cobros_si(
    crear_poliza, estados, usuario_asesor, crear_usuario
):
    propia = crear_poliza(asesor=usuario_asesor)
    cobros = crear_usuario(correo="cobros@amerseguros.com", rol=Usuario.Rol.COBROS)

    with pytest.raises(AccesoNegado):
        siniestros.registrar(usuario_asesor, propia.pk, datos())
    assert siniestros.registrar(cobros, propia.pk, datos()).numero == 1


# --- CA-4 / CA-5: historial ------------------------------------------------------------------


def test_hu030_ca4_historial_con_todos_los_tipos_y_la_cadena(crear_poliza, estados, usuario_admin):
    origen = crear_poliza(asesor=usuario_admin, estado=Poliza.Estado.RENOVADA)
    registrar_evento(usuario_admin, Bitacora.Accion.CREAR, origen, resumen="Registró el origen")
    poliza = crear_poliza(asesor=usuario_admin, poliza_origen=origen, es_renovacion=True)
    registrar_evento(usuario_admin, Bitacora.Accion.CREAR, poliza, resumen="Registró la póliza")
    renovacion = crear_poliza(asesor=usuario_admin, poliza_origen=poliza, es_renovacion=True)
    registrar_evento(
        usuario_admin, Bitacora.Accion.CREAR, renovacion, resumen="Registró la renovación"
    )
    registrar_evento(
        usuario_admin,
        Bitacora.Accion.CAMBIAR_ESTADO,
        poliza,
        resumen="Renovada por la póliza X",
        datos={"renovacion_id": renovacion.pk},
    )
    registrar_evento(usuario_admin, Bitacora.Accion.EDITAR, poliza, resumen="Editó algo")
    registrar_evento(usuario_admin, Bitacora.Accion.CAMBIAR_ESTADO, poliza, resumen="Cancelada")
    siniestros.registrar(usuario_admin, poliza.pk, datos())
    registrar_evento(
        usuario_admin,
        Bitacora.Accion.CREAR,
        origen,
        resumen="Archivo del origen",
        datos={"tipo": "archivo"},
    )

    entradas = historial.historial(usuario_admin, poliza.pk)

    tipos = [e["tipo"] for e in entradas]
    assert tipos == [
        "siniestro",
        "estado",
        "edicion",
        "renovacion",
        "renovacion",
        "creacion",
        "renovacion",
    ]
    assert [e["poliza_numero"] for e in entradas][-1] == origen.numero
    assert entradas[4]["poliza_numero"] == renovacion.numero
    assert entradas[3]["poliza_numero"] == poliza.numero
    assert all(e["usuario"] == "Laura Gómez" and e["fecha"] for e in entradas)
    fechas = [e["fecha"] for e in entradas]
    assert fechas == sorted(fechas, reverse=True)
    # Los eventos del origen que no son su alta no entran.
    assert "Archivo del origen" not in [e["resumen"] for e in entradas]


def test_hu030_cadena_tolera_ciclos(crear_poliza, usuario_admin):
    a = crear_poliza(asesor=usuario_admin)
    b = crear_poliza(asesor=usuario_admin, poliza_origen=a)
    Poliza.objects.filter(pk=a.pk).update(poliza_origen=b)
    a.refresh_from_db()
    assert historial.cadena(a) == [b]


def test_hu030_ca5_la_bitacora_no_se_edita_ni_se_borra(poliza, usuario_admin):
    evento = registrar_evento(usuario_admin, Bitacora.Accion.CREAR, poliza, resumen="x")
    evento.resumen = "otro"
    with pytest.raises(ValidationError):
        evento.save()
    with pytest.raises(ValidationError):
        evento.delete()


# --- API -------------------------------------------------------------------------------------


def test_hu030_endpoints(poliza, estados, cliente_admin):
    base = f"/api/polizas/{poliza.pk}"
    cuerpo = {
        "fecha_ocurrencia": (HOY - timedelta(days=1)).isoformat(),
        "descripcion": "Choque",
        "valor_reclamado": "3500000",
    }

    r = cliente_admin.post(f"{base}/siniestros", cuerpo)
    assert r.status_code == 201, r.content
    s = r.json()
    assert s["estado"] == {
        "id": estados["Solicitado"].pk,
        "nombre": "Solicitado",
        "color": "#1466D6",
    }
    assert s["cambios"][0]["usuario"] == "Laura Gómez"

    r = cliente_admin.patch(
        f"/api/siniestros/{s['id']}/estado", {"estado_id": estados["En proceso"].pk}
    )
    assert r.status_code == 200, r.content
    assert r.json()["estado"]["color"] == "#C77A05"
    assert [c["estado_nuevo"] for c in r.json()["cambios"]] == ["En proceso", "Solicitado"]

    lista = cliente_admin.get(f"{base}/siniestros").json()
    assert len(lista) == 1
    assert cliente_admin.get(base).json()["contadores"]["siniestros"] == 1

    fuera = {**cuerpo, "fecha_ocurrencia": (poliza.fecha_inicio - timedelta(days=5)).isoformat()}
    r = cliente_admin.post(f"{base}/siniestros", fuera)
    assert r.status_code == 409 and r.json()["codigo"] == "fuera_de_vigencia"

    hist = cliente_admin.get(f"{base}/historial").json()
    assert [h["tipo"] for h in hist[:2]] == ["siniestro", "siniestro"]
    assert hist[0]["cambios"] == [
        {"campo": "estado", "antes": "Solicitado", "despues": "En proceso"}
    ]
    assert hist[0]["etiqueta"] == "Siniestro"


def test_hu030_ca5_api_sin_rutas_de_edicion_del_historial(poliza, cliente_admin):
    url = f"/api/polizas/{poliza.pk}/historial"
    for metodo in (cliente_admin.put, cliente_admin.patch, cliente_admin.delete):
        assert metodo(url, {}).status_code == 405


def test_hu030_endpoints_permisos(poliza, estados, usuario_admin, cliente_de, crear_usuario):
    s = siniestros.registrar(usuario_admin, poliza.pk, datos())
    # HU-049: el asesor comercial consulta, pero no cambia el estado.
    asesor = cliente_de(crear_usuario(correo="asesor@amerseguros.com", rol=Usuario.Rol.ASESOR))
    assert asesor.get(f"/api/polizas/{poliza.pk}/siniestros").status_code == 200
    assert asesor.get(f"/api/polizas/{poliza.pk}/historial").status_code == 200
    r = asesor.patch(f"/api/siniestros/{s.pk}/estado", {"estado_id": estados["En proceso"].pk})
    assert r.status_code == 403
    assert asesor.patch("/api/siniestros/999999/estado", {"estado_id": 1}).status_code == 403
    assert CambioEstadoSiniestro.objects.count() == 1
