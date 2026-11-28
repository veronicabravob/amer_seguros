"""HU-027: anexos de póliza (apps.polizas.anexos, design D1–D9)."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.core.excepciones import AccesoNegado, ReglaDeNegocio
from apps.core.models import Bitacora
from apps.parametros.models import MotivoPoliza
from apps.parametros.usos import contar_usos
from apps.polizas import anexos, services
from apps.polizas.models import Anexo, Poliza
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal


@pytest.fixture
def motivo(db):
    return MotivoPoliza.objects.create(nombre="Cambio valor asegurado", anexo=True)


@pytest.fixture
def poliza(crear_poliza, usuario_admin):
    return crear_poliza(asesor=usuario_admin)


def datos(motivo, **extra):
    return {"motivo_id": motivo.pk, "fecha": HOY, "descripcion": "Sube el valor", **extra}


# --- CA-1 / RN-2: registro y consecutivo ----------------------------------------------------


def test_hu027_ca1_rn2_consecutivo_por_poliza(poliza, crear_poliza, motivo, usuario_admin):
    otra = crear_poliza(asesor=usuario_admin)

    a1 = anexos.registrar(usuario_admin, poliza.pk, datos(motivo))
    a2 = anexos.registrar(usuario_admin, poliza.pk, datos(motivo))
    b1 = anexos.registrar(usuario_admin, otra.pk, datos(motivo))

    assert (a1.numero, a2.numero, b1.numero) == (1, 2, 1)
    assert services.contadores(poliza)["anexos"] == 2


def test_hu027_rn1_el_anexo_no_cambia_el_numero_de_la_poliza(poliza, motivo, usuario_admin):
    numero = poliza.numero
    anexos.registrar(usuario_admin, poliza.pk, datos(motivo, prima_neta=D("1500000")))

    poliza.refresh_from_db()
    assert poliza.numero == numero


def test_hu027_ca1_deja_el_evento_en_la_actividad(poliza, motivo, usuario_admin):
    anexo = anexos.registrar(usuario_admin, poliza.pk, datos(motivo))

    evento = Bitacora.objects.filter(entidad="polizas.Poliza", entidad_id=str(poliza.pk)).first()
    assert evento.resumen == "Registró el anexo N.º 1 (Cambio valor asegurado)"
    assert evento.datos["tipo"] == "anexo"
    assert evento.datos["anexo_id"] == anexo.pk
    assert evento.usuario == usuario_admin


def test_hu027_descripcion_obligatoria_y_normalizada(poliza, motivo, usuario_admin):
    with pytest.raises(ValidationError) as error:
        anexos.registrar(usuario_admin, poliza.pk, datos(motivo, descripcion="   "))
    assert "descripcion" in error.value.message_dict

    anexo = anexos.registrar(usuario_admin, poliza.pk, datos(motivo, descripcion=" Sube   el  "))
    assert anexo.descripcion == "Sube el"


# --- CA-2: motivos válidos -----------------------------------------------------------------


@pytest.mark.parametrize(
    "campos",
    [
        {"nombre": "Vendió el objeto", "cancelacion": True},
        {"nombre": "Prórroga inactiva", "anexo": True, "activo": False},
    ],
)
def test_hu027_ca2_rechaza_motivos_sin_marca_o_inactivos(poliza, usuario_admin, campos):
    otro = MotivoPoliza.objects.create(**campos)

    with pytest.raises(ValidationError) as error:
        anexos.registrar(usuario_admin, poliza.pk, datos(otro))
    assert error.value.message_dict["motivo_id"] == [anexos.MENSAJE_MOTIVO]


def test_hu027_ca2_sin_motivo(poliza, usuario_admin):
    with pytest.raises(ValidationError) as error:
        anexos.registrar(usuario_admin, poliza.pk, {"fecha": HOY, "descripcion": "x"})
    assert "motivo_id" in error.value.message_dict


def test_hu006_rn3_motivo_usado_por_un_anexo_cuenta_como_uso(poliza, motivo, usuario_admin):
    assert contar_usos(motivo) == 0
    anexos.registrar(usuario_admin, poliza.pk, datos(motivo))
    assert contar_usos(motivo) == 1


# --- CA-4: póliza no vigente ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("extra", "mensaje"),
    [
        ({"estado": Poliza.Estado.CANCELADA}, anexos.MENSAJE_CANCELADA),
        ({"estado": Poliza.Estado.RENOVADA}, anexos.MENSAJE_RENOVADA),
        ({"inicio": -400, "fin": -1}, anexos.MENSAJE_VENCIDA),
    ],
)
def test_hu027_ca4_poliza_no_vigente(crear_poliza, motivo, usuario_admin, extra, mensaje):
    poliza = crear_poliza(asesor=usuario_admin, **extra)
    assert anexos.disponibilidad(poliza) == anexos.Disponibilidad(False, mensaje)

    with pytest.raises(ReglaDeNegocio) as error:
        anexos.registrar(usuario_admin, poliza.pk, datos(motivo, fecha=poliza.fecha_inicio))
    assert error.value.codigo == "poliza_no_vigente"
    assert error.value.mensaje == mensaje
    assert not Anexo.objects.exists()


def test_hu027_ca4_por_vencer_y_vence_hoy_admiten_anexos(crear_poliza, motivo, usuario_admin):
    for fin in (10, 0):
        poliza = crear_poliza(asesor=usuario_admin, inicio=-300, fin=fin)
        assert anexos.disponibilidad(poliza).disponible
        assert anexos.registrar(usuario_admin, poliza.pk, datos(motivo)).numero == 1


# --- CA-5: fecha dentro de la vigencia -----------------------------------------------------


@pytest.mark.parametrize("delta", [-1, 1])
def test_hu027_ca5_fecha_fuera_de_la_vigencia(poliza, motivo, usuario_admin, delta):
    fecha = poliza.fecha_inicio + timedelta(days=delta) if delta < 0 else poliza.fecha_fin
    fecha = fecha + timedelta(days=delta) if delta > 0 else fecha

    with pytest.raises(ValidationError) as error:
        anexos.registrar(usuario_admin, poliza.pk, datos(motivo, fecha=fecha))
    assert error.value.message_dict["fecha"][0].startswith("La fecha del anexo debe estar")


def test_hu027_ca5_bordes_de_la_vigencia_se_admiten(poliza, motivo, usuario_admin):
    for fecha in (poliza.fecha_inicio, poliza.fecha_fin):
        anexos.registrar(usuario_admin, poliza.pk, datos(motivo, fecha=fecha))
    assert poliza.anexos.count() == 2


def test_hu027_ca5_sin_fecha(poliza, motivo, usuario_admin):
    with pytest.raises(ValidationError) as error:
        anexos.registrar(usuario_admin, poliza.pk, datos(motivo, fecha=None))
    assert "fecha" in error.value.message_dict


# --- CA-3 / RN-3: nueva liquidación --------------------------------------------------------


def test_hu027_rn3_cambio_de_prima_liquida_de_nuevo_y_conserva_la_anterior(
    poliza, motivo, usuario_admin
):
    anexo = anexos.registrar(usuario_admin, poliza.pk, datos(motivo, prima_neta=D("1200000")))

    poliza.refresh_from_db()
    assert (poliza.prima_neta, poliza.valor_iva, poliza.prima_total) == (
        D("1200000"),
        D("228000"),
        D("1428000"),
    )
    assert poliza.total_pagar == D("1428000")
    # Comisión de la agencia sobre la nueva prima neta con el 15 % congelado.
    assert poliza.valor_comision == D("180000")
    anexo.refresh_from_db()
    assert anexo.cambia_valores
    assert D(anexo.liquidacion_anterior["prima_neta"]) == D("1000000")
    assert D(anexo.liquidacion_anterior["prima_total"]) == D("1190000")
    assert D(anexo.liquidacion_nueva["prima_total"]) == D("1428000")


def test_hu027_rn3_usa_los_porcentajes_congelados_no_los_del_ramo(
    crear_poliza, motivo, usuario_admin
):
    poliza = crear_poliza(
        asesor=usuario_admin, pct_iva=D("5"), gastos_expedicion=D("10000"), pct_comision=D("8")
    )
    anexos.registrar(usuario_admin, poliza.pk, datos(motivo, prima_neta=D("2000000")))

    poliza.refresh_from_db()
    assert poliza.valor_iva == D("100000")
    assert poliza.total_pagar == D("2110000")
    assert poliza.valor_comision == D("160000")


def test_hu027_ca3_solo_valor_asegurado(poliza, motivo, usuario_admin):
    anexo = anexos.registrar(usuario_admin, poliza.pk, datos(motivo, valor_asegurado=D("80000000")))

    poliza.refresh_from_db()
    assert poliza.valor_asegurado == D("80000000")
    assert poliza.prima_neta == D("1000000")
    assert anexo.prima_neta is None
    assert anexo.valor_asegurado == D("80000000")
    evento = Bitacora.objects.filter(entidad_id=str(poliza.pk)).first()
    assert evento.datos["cambios"] == {"valor_asegurado": {"antes": "0.00", "despues": "80000000"}}


def test_hu027_ca3_los_valores_anteriores_quedan_en_la_actividad(poliza, motivo, usuario_admin):
    anexos.registrar(usuario_admin, poliza.pk, datos(motivo, prima_neta=D("1200000")))

    evento = Bitacora.objects.filter(entidad_id=str(poliza.pk)).first()
    assert evento.datos["cambios"]["prima_neta"] == {"antes": "1000000.00", "despues": "1200000"}
    assert evento.datos["cambios"]["prima_total"]["antes"] == "1190000.00"


def test_hu027_sin_cambio_de_valores_no_hay_liquidacion(poliza, motivo, usuario_admin):
    mismo = anexos.registrar(usuario_admin, poliza.pk, datos(motivo, prima_neta=poliza.prima_neta))
    nada = anexos.registrar(usuario_admin, poliza.pk, datos(motivo))

    for anexo in (mismo, nada):
        assert not anexo.cambia_valores
        assert anexo.liquidacion_anterior == {} and anexo.prima_neta is None
    poliza.refresh_from_db()
    assert poliza.prima_total == D("1190000")


def test_hu027_d7_no_cambia_la_comision_congelada_del_vendedor(crear_poliza, motivo, usuario_admin):
    poliza = crear_poliza(
        asesor=usuario_admin, vendedor_valor_comision=D("50000"), vendedor_neto=D("45000")
    )
    anexos.registrar(usuario_admin, poliza.pk, datos(motivo, prima_neta=D("3000000")))

    poliza.refresh_from_db()
    assert (poliza.vendedor_valor_comision, poliza.vendedor_neto) == (D("50000"), D("45000"))


@pytest.mark.parametrize(
    ("campo", "valor"),
    [("prima_neta", D("0")), ("prima_neta", D("-1")), ("valor_asegurado", D("-1"))],
)
def test_hu027_valores_no_validos(poliza, motivo, usuario_admin, campo, valor):
    with pytest.raises(ValidationError) as error:
        anexos.registrar(usuario_admin, poliza.pk, datos(motivo, **{campo: valor}))
    assert campo in error.value.message_dict


# --- D8: permisos ---------------------------------------------------------------------------


def test_hu027_d8_el_asesor_solo_en_sus_polizas(crear_poliza, motivo, usuario_asesor, usuario):
    ajena = crear_poliza(asesor=usuario)
    propia = crear_poliza(asesor=usuario_asesor)

    with pytest.raises(AccesoNegado):
        anexos.registrar(usuario_asesor, ajena.pk, datos(motivo))
    assert anexos.registrar(usuario_asesor, propia.pk, datos(motivo)).numero == 1


# --- API (D9) -------------------------------------------------------------------------------


def test_hu027_endpoints_crear_listar_y_contador(poliza, motivo, cliente_admin):
    url = f"/api/polizas/{poliza.pk}/anexos"
    r = cliente_admin.post(url, datos(motivo, fecha=HOY.isoformat(), prima_neta="1200000"))
    assert r.status_code == 201, r.content
    cuerpo = r.json()
    assert cuerpo["numero"] == 1
    assert cuerpo["motivo"] == "Cambio valor asegurado"
    assert cuerpo["cambia_valores"] is True
    assert cuerpo["anterior"]["prima_neta"] == "1000000.00"
    assert cuerpo["nueva"]["total_pagar"] == "1428000"
    assert "valor_comision" not in cuerpo["nueva"]
    assert cuerpo["creado_por"] == "Laura Gómez"

    cliente_admin.post(url, datos(motivo, fecha=HOY.isoformat(), descripcion="Otro"))
    lista = cliente_admin.get(url).json()
    assert [a["numero"] for a in lista] == [2, 1]
    assert lista[0]["anterior"] is None

    detalle = cliente_admin.get(f"/api/polizas/{poliza.pk}").json()
    assert detalle["contadores"]["anexos"] == 2
    assert detalle["anexos"] == {"disponible": True, "motivo": ""}
    assert detalle["liquidacion"]["prima_total"] == "1428000.00"


def test_hu027_endpoint_errores(crear_poliza, motivo, cliente_admin, usuario_admin):
    vencida = crear_poliza(asesor=usuario_admin, inicio=-400, fin=-1)
    r = cliente_admin.post(
        f"/api/polizas/{vencida.pk}/anexos", datos(motivo, fecha=vencida.fecha_fin.isoformat())
    )
    assert r.status_code == 409
    assert r.json()["codigo"] == "poliza_no_vigente"
    assert cliente_admin.get(f"/api/polizas/{vencida.pk}").json()["anexos"] == {
        "disponible": False,
        "motivo": anexos.MENSAJE_VENCIDA,
    }

    vigente = crear_poliza(asesor=usuario_admin)
    fuera = (vigente.fecha_fin + timedelta(days=1)).isoformat()
    r = cliente_admin.post(f"/api/polizas/{vigente.pk}/anexos", datos(motivo, fecha=fuera))
    assert r.status_code == 422
    assert r.json()["campo"] == "fecha"

    assert (
        cliente_admin.post(
            "/api/polizas/999999/anexos", datos(motivo, fecha="2026-06-15")
        ).status_code
        == 404
    )
    assert cliente_admin.get("/api/polizas/999999/anexos").status_code == 404


def test_hu027_endpoint_permisos(poliza, motivo, cliente_de, crear_usuario, cliente_api):
    cobros = cliente_de(crear_usuario(correo="cobros@amerseguros.com", rol=Usuario.Rol.COBROS))
    asesor = cliente_de(crear_usuario(correo="otro.asesor@amerseguros.com", rol=Usuario.Rol.ASESOR))
    url = f"/api/polizas/{poliza.pk}/anexos"

    assert cobros.get(url).status_code == 200
    assert cobros.post(url, datos(motivo, fecha=HOY.isoformat())).status_code == 403
    # El asesor tiene la acción, pero la póliza no es suya (alcance "propias").
    assert asesor.post(url, datos(motivo, fecha=HOY.isoformat())).status_code == 403
    assert cliente_api.get(url).status_code == 401
    assert not Anexo.objects.exists()
