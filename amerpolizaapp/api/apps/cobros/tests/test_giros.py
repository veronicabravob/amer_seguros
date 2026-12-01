"""HU-035: por pagar a aseguradoras y giros (design D2–D9). Datos ficticios."""

import json
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.catalogos import services as catalogos
from apps.cobros import giros, recibos
from apps.cobros.models import DetalleGiro, GiroAseguradora
from apps.core.excepciones import AccesoNegado, ReglaDeNegocio
from apps.core.models import Bitacora
from apps.polizas import cobros, cuotas
from apps.polizas.models import AplicacionPago, Cuota, PagoCobro, Poliza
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
def admin(usuario):
    return usuario


@pytest.fixture
def aseguradora(crear_aseguradora):
    return crear_aseguradora(nombre="Seguros del Valle", cuenta_bancaria="Bancolombia 123-456")


@pytest.fixture
def nueva_poliza(crear_poliza, crear_cliente_poliza, aseguradora):
    """Fábrica: póliza Mensual de 1.200.000 (12 cuotas de 100.000) con comisión neta 100.000."""

    def _crear(numero, cliente="Constructora Andina SAS", **extra):
        extra.setdefault("aseguradora", aseguradora)
        poliza = crear_poliza(
            numero=numero,
            inicio=-10,
            fin=355,
            cliente=crear_cliente_poliza(nombre=cliente),
            **extra,
        )
        poliza.periodicidad = P.MENSUAL
        poliza.total_pagar = D("1200000")
        poliza.comision_neta = D("100000")
        poliza.save()
        cuotas.sincronizar(poliza)
        return poliza

    return _crear


@pytest.fixture
def mensual(nueva_poliza):
    return nueva_poliza("GIR-1")


def pagar(usuario, poliza, valor, **datos):
    datos.setdefault("medio", "efectivo")
    return cobros.registrar_pago(usuario, poliza.pk, {"valor": D(valor), **datos})


def cuota(poliza, numero):
    return Cuota.objects.get(poliza=poliza, numero=numero)


def girar(usuario, aseguradora, **datos):
    datos.setdefault("medio", "transferencia")
    datos.setdefault("referencia", "TRF-0001")
    return giros.registrar(usuario, {"aseguradora_id": aseguradora.pk, **datos})


def saldo_de(aseguradora, usuario=None):
    filas = giros.resumen(usuario)["resultados"]
    return next(f for f in filas if f["aseguradora_id"] == aseguradora.pk)


# --- lo adeudado (CA-1, CA-2, D2) -----------------------------------------------------------


def test_hu035_ca1_saldo_y_detalle_por_aseguradora(cobrador, aseguradora, mensual, nueva_poliza):
    otra = nueva_poliza("GIR-2", cliente="Lucía Méndez")
    pagar(cobrador, mensual, "100000", fecha=HOY - timedelta(days=3))
    pagar(cobrador, otra, "50000")

    fila = saldo_de(aseguradora)
    assert (fila["recibido"], fila["girado"], fila["saldo"]) == (D("150000"), D(0), D("150000"))
    assert (fila["cuotas"], fila["desde"], fila["gira_neto"]) == (2, HOY - timedelta(days=3), False)
    # HU-020 RN-2: sin `comisiones.ver` no hay valores de comisión, sólo el neto.
    assert fila["comision"] is None and fila["neto"] == D("150000")

    detalle = giros.detalle(cobrador, aseguradora.pk)
    assert detalle["aseguradora"]["cuenta_bancaria"] == "Bancolombia 123-456"
    assert [(c["poliza_numero"], c["etiqueta"], c["pendiente"]) for c in detalle["cuotas"]] == [
        ("GIR-1", "1/12", D("100000")),
        ("GIR-2", "1/12", D("50000")),
    ]
    primera = detalle["cuotas"][0]
    assert (
        primera["recibos"][0].startswith("RC") and primera["cliente"] == "Constructora Andina SAS"
    )
    assert detalle["totales"]["saldo"] == D("150000") and detalle["puede_girar"] is True


def test_hu035_ca2_pagos_directos_y_sin_dato_no_generan_deuda(cobrador, aseguradora, mensual):
    pagar(cobrador, mensual, "100000", recibido_por="aseguradora", medio="link_aseguradora")
    # HU-039 D2: lo pagado en el sistema anterior es un pago `sin_dato` aplicado a las cuotas.
    anterior = PagoCobro.objects.create(
        poliza=mensual,
        valor=D("300000"),
        fecha=HOY,
        recibido_por=PagoCobro.RecibidoPor.SIN_DATO,
        medio=PagoCobro.Medio.OTRO,
        referencia="Pagado en el sistema anterior",
    )
    cuotas.aplicar(anterior, anterior.valor)

    assert giros.resumen(cobrador)["resultados"] == []
    assert giros.detalle(cobrador, aseguradora.pk)["cuotas"] == []
    with pytest.raises(ReglaDeNegocio) as error:
        girar(cobrador, aseguradora, todo=True)
    assert error.value.codigo == "giro_sin_saldo"


# --- registrar (CA-3, D3) -------------------------------------------------------------------


def test_hu035_ca3_giro_parcial_de_una_cuota(cobrador, aseguradora, mensual):
    pagar(cobrador, mensual, "100000")
    primera = cuota(mensual, 1)

    giro = girar(
        cobrador,
        aseguradora,
        cuotas=[{"cuota_id": primera.pk, "valor": D("40000")}],
        referencia="  TRF   998877 ",
        observacion="Primer abono",
    )

    assert (giro.numero, giro.consecutivo, giro.fecha) == ("GA-000001", 1, HOY)
    assert (giro.referencia, giro.observacion) == ("TRF 998877", "Primer abono")
    assert (giro.total_primas, giro.total_comision, giro.valor) == (D("40000"), D(0), D("40000"))
    assert list(giro.detalles.values_list("valor", flat=True)) == [D("40000")]
    fila = giros.detalle(cobrador, aseguradora.pk)["cuotas"][0]
    assert (fila["recibido"], fila["girado"], fila["pendiente"]) == (
        D("100000"),
        D("40000"),
        D("60000"),
    )
    evento = Bitacora.objects.get(entidad="cobros.GiroAseguradora", entidad_id=str(giro.pk))
    assert evento.resumen == "Registró el giro GA-000001 a Seguros del Valle por $ 40.000 (1 cuota)"
    assert evento.usuario == cobrador

    segundo = girar(cobrador, aseguradora, cuotas=[{"cuota_id": primera.pk}])
    assert (segundo.numero, segundo.valor) == ("GA-000002", D("60000"))
    assert giros.detalle(cobrador, aseguradora.pk)["cuotas"] == []


def test_hu035_ca3_girar_todo_lo_pendiente_y_nada_dos_veces(cobrador, aseguradora, nueva_poliza):
    una, otra = nueva_poliza("GIR-1"), nueva_poliza("GIR-2")
    pagar(cobrador, una, "150000")  # 1/12 completa y 2/12 con 50.000
    pagar(cobrador, otra, "100000")

    giro = girar(cobrador, aseguradora, todo=True, fecha=HOY - timedelta(days=1))

    assert giro.total_primas == D("250000") and giro.fecha == HOY - timedelta(days=1)
    assert giro.detalles.count() == 3
    fila = saldo_de(aseguradora)
    assert (fila["girado"], fila["saldo"], fila["cuotas"]) == (D("250000"), D(0), 0)
    evento = Bitacora.objects.get(entidad="cobros.GiroAseguradora", entidad_id=str(giro.pk))
    assert evento.resumen.endswith("(3 cuotas)") and evento.datos["todo"] is True
    with pytest.raises(ReglaDeNegocio):
        girar(cobrador, aseguradora, todo=True)


def test_hu035_reparte_la_cuota_entre_sus_aplicaciones(cobrador, aseguradora, mensual):
    pagar(cobrador, mensual, "30000", fecha=HOY - timedelta(days=2))
    pagar(cobrador, mensual, "50000")
    primera = cuota(mensual, 1)

    giro = girar(cobrador, aseguradora, cuotas=[{"cuota_id": primera.pk, "valor": D("45000")}])

    partes = list(giro.detalles.order_by("aplicacion__pago__fecha").values_list("valor", flat=True))
    assert partes == [D("30000"), D("15000")]
    assert giros.detalle(cobrador, aseguradora.pk)["cuotas"][0]["pendiente"] == D("35000")


@pytest.mark.parametrize(
    ("datos", "campo"),
    [
        ({"fecha": HOY + timedelta(days=1)}, "fecha"),
        ({"medio": "bitcoin"}, "medio"),
        ({"referencia": "   "}, "referencia"),
        ({"cuotas": []}, "cuotas"),
        ({"cuotas": [{"cuota_id": 99999}]}, "cuotas"),
        ({"valor": D("100001")}, "cuotas"),
        ({"valor": D("0")}, "cuotas"),
        ({"duplicada": True}, "cuotas"),
        ({"sin_saldo": True}, "cuotas"),
    ],
)
def test_hu035_validaciones_del_giro(cobrador, aseguradora, mensual, datos, campo):
    pagar(cobrador, mensual, "100000")
    primera = cuota(mensual, 1)
    item = {"cuota_id": primera.pk}
    if "valor" in datos:
        item["valor"] = datos.pop("valor")
    if datos.pop("duplicada", False):
        datos["cuotas"] = [item, item]
    if datos.pop("sin_saldo", False):
        datos["cuotas"] = [{"cuota_id": cuota(mensual, 2).pk}]
    datos.setdefault("cuotas", [item])

    with pytest.raises(ValidationError) as error:
        girar(cobrador, aseguradora, **datos)

    assert campo in error.value.message_dict
    assert not GiroAseguradora.objects.exists()


def test_hu035_aseguradora_inexistente_o_sin_permiso(cobrador, usuario_asesor, aseguradora):
    with pytest.raises(ValidationError) as error:
        giros.registrar(cobrador, {"aseguradora_id": None, "todo": True})
    assert "aseguradora_id" in error.value.message_dict
    with pytest.raises(AccesoNegado):
        girar(usuario_asesor, aseguradora, todo=True)


def test_hu035_cuota_de_otra_aseguradora(
    cobrador, aseguradora, mensual, nueva_poliza, crear_aseguradora
):
    ajena = nueva_poliza("OTRA-1", aseguradora=crear_aseguradora(nombre="Previsora Andina"))
    pagar(cobrador, mensual, "100000")
    pagar(cobrador, ajena, "100000")

    with pytest.raises(ValidationError):
        girar(cobrador, aseguradora, cuotas=[{"cuota_id": cuota(ajena, 1).pk}])

    nombres = [f["aseguradora"] for f in giros.resumen(cobrador)["resultados"]]
    assert sorted(nombres) == ["Previsora Andina", "Seguros del Valle"]


# --- giro neto de comisión (CA-4, D4) -------------------------------------------------------


def test_hu035_ca4_giro_neto_de_comision(cobrador, admin, aseguradora, mensual):
    aseguradora.gira_neto = True
    aseguradora.save()
    pagar(cobrador, mensual, "120000")

    fila = saldo_de(aseguradora, admin)
    assert (fila["saldo"], fila["comision"], fila["neto"]) == (
        D("120000"),
        D("10000"),
        D("110000"),
    )
    detalle = giros.detalle(admin, aseguradora.pk)
    assert [c["comision"] for c in detalle["cuotas"]] == [D("8333"), D("1667")]
    assert [c["neto"] for c in detalle["cuotas"]] == [D("91667"), D("18333")]
    assert detalle["totales"]["neto"] == D("110000")
    # Cobros gira sin ver la comisión (HU-020 RN-2): sólo el neto a girar.
    para_cobros = giros.detalle(cobrador, aseguradora.pk)
    assert [c["comision"] for c in para_cobros["cuotas"]] == [None, None]
    assert para_cobros["totales"]["comision"] is None
    assert para_cobros["totales"]["neto"] == D("110000")
    assert saldo_de(aseguradora, cobrador)["comision"] is None

    giro = girar(cobrador, aseguradora, todo=True)

    assert giro.gira_neto is True
    assert (giro.total_primas, giro.total_comision, giro.valor) == (
        D("120000"),
        D("10000"),
        D("110000"),
    )
    comprobante = giros.detalle_giro(admin, giro.pk)
    assert [c["comision"] for c in comprobante["cuotas"]] == [D("8333"), D("1667")]
    oculto = giros.detalle_giro(cobrador, giro.pk)
    assert oculto["total_comision"] is None and oculto["valor"] == D("110000")
    assert [c["comision"] for c in oculto["cuotas"]] == [None, None]
    assert giros.listar(cobrador, None)["resultados"][0]["total_comision"] is None
    assert giros.listar(admin, None)["resultados"][0]["total_comision"] == D("10000")
    assert sum(DetalleGiro.objects.values_list("comision", flat=True)) == D("10000")


def test_hu035_comision_sin_total_a_pagar(mensual):
    mensual.total_pagar = D(0)
    assert giros.comision_de(mensual, D("50000")) == D(0)


# --- recibo anulado (D5) --------------------------------------------------------------------


def test_hu035_recibo_anulado_despues_de_girar_es_saldo_a_favor(
    cobrador, admin, aseguradora, mensual, nueva_poliza
):
    pago = pagar(cobrador, mensual, "80000")
    primero = girar(cobrador, aseguradora, todo=True)
    recibos.anular(admin, pago.recibo_id, "Cheque devuelto por el banco")

    fila = saldo_de(aseguradora)
    assert (fila["saldo"], fila["a_favor"], fila["cuotas"]) == (D("-80000"), D("-80000"), 0)
    detalle = giros.detalle(cobrador, aseguradora.pk)
    assert [(c["pendiente"], c["a_favor"]) for c in detalle["cuotas"]] == [(D("-80000"), True)]
    assert detalle["puede_girar"] is False
    with pytest.raises(ReglaDeNegocio):
        girar(cobrador, aseguradora, todo=True)

    otra = nueva_poliza("GIR-2")
    pagar(cobrador, otra, "200000")
    assert saldo_de(aseguradora)["saldo"] == D("120000")

    siguiente = girar(cobrador, aseguradora, cuotas=[{"cuota_id": cuota(otra, 1).pk}])

    assert siguiente.total_primas == D("20000")  # 100.000 de la cuota − 80.000 a favor
    comprobante = giros.detalle_giro(cobrador, siguiente.pk)
    assert comprobante["saldo_a_favor"] == D("-80000")
    assert [c["valor"] for c in comprobante["cuotas"]] == [D("-80000"), D("100000")]
    assert saldo_de(aseguradora)["saldo"] == D("100000")
    assert primero.estado == GiroAseguradora.Estado.REGISTRADO


def test_hu035_recibo_anulado_antes_de_girar_no_se_lista(cobrador, admin, aseguradora, mensual):
    pago = pagar(cobrador, mensual, "100000")
    pagar(cobrador, mensual, "70000")
    recibos.anular(admin, pago.recibo_id, "Recibo emitido a otro cliente")

    detalle = giros.detalle(cobrador, aseguradora.pk)
    assert [c["pendiente"] for c in detalle["cuotas"]] == [D("70000")]

    giro = girar(cobrador, aseguradora, todo=True)

    # El pago anulado y su reverso se saldan juntos (+100.000 y −100.000) sin cambiar el total.
    assert giro.total_primas == D("70000")
    assert sorted(giro.detalles.values_list("valor", flat=True)) == [
        D("-100000"),
        D("70000"),
        D("100000"),
    ]
    assert giros.aplicaciones_con_pendiente(aseguradora.pk).count() == 0


# --- anular un giro (D6) --------------------------------------------------------------------


def test_hu035_anular_giro(cobrador, admin, aseguradora, mensual):
    pagar(cobrador, mensual, "100000")
    giro = girar(cobrador, aseguradora, todo=True)
    with pytest.raises(AccesoNegado):
        giros.anular(cobrador, giro.pk, "Transferencia devuelta por el banco")
    with pytest.raises(ValidationError):
        giros.anular(admin, giro.pk, "corto")

    giros.anular(admin, giro.pk, "  Transferencia   devuelta por el banco ")

    giro.refresh_from_db()
    assert giro.estado == GiroAseguradora.Estado.ANULADO
    assert (giro.motivo_anulacion, giro.anulado_por) == (
        "Transferencia devuelta por el banco",
        admin,
    )
    assert saldo_de(aseguradora)["saldo"] == D("100000")
    comprobante = giros.detalle_giro(admin, giro.pk)
    assert comprobante["estado_texto"] == "Anulado" and comprobante["puede_anular"] is False
    assert comprobante["anulado_por"] == admin.nombre
    evento = Bitacora.objects.get(
        entidad="cobros.GiroAseguradora", entidad_id=str(giro.pk), accion="cambiar_estado"
    )
    assert evento.resumen == f"Anuló el giro {giro.numero}: Transferencia devuelta por el banco"
    with pytest.raises(ReglaDeNegocio) as error:
        giros.anular(admin, giro.pk, "Otra vez lo mismo")
    assert error.value.codigo == "giro_anulado"
    assert girar(cobrador, aseguradora, todo=True).total_primas == D("100000")


def test_hu035_anular_un_giro_que_ya_desconto_un_saldo_a_favor(
    cobrador, admin, aseguradora, mensual, nueva_poliza
):
    """Anular el primer giro después de que el segundo descontó su reverso: AMER vuelve a deber
    lo que el primero no envió."""
    pago = pagar(cobrador, mensual, "80000")
    primero = girar(cobrador, aseguradora, todo=True)
    recibos.anular(admin, pago.recibo_id, "Cheque devuelto por el banco")
    otra = nueva_poliza("GIR-2")
    pagar(cobrador, otra, "100000")
    girar(cobrador, aseguradora, todo=True)  # 100.000 − 80.000

    giros.anular(admin, primero.pk, "Transferencia nunca salió del banco")

    assert saldo_de(aseguradora)["saldo"] == D("80000")


# --- consulta ---------------------------------------------------------------------------------


def test_hu035_listado_y_comprobante(cobrador, admin, aseguradora, mensual, crear_aseguradora):
    otra = crear_aseguradora(nombre="Previsora Andina")
    pagar(cobrador, mensual, "100000")
    giro = girar(cobrador, aseguradora, todo=True, medio="cheque")

    pagina = giros.listar(cobrador, None)
    assert pagina["total"] == 1 and pagina["aseguradoras"] == [
        {"id": aseguradora.pk, "nombre": "Seguros del Valle"}
    ]
    assert pagina["resultados"][0]["medio_texto"] == "Cheque"
    assert giros.listar(cobrador, otra.pk)["total"] == 0
    assert giros.listar(cobrador, None, pagina=9, tam=0)["pagina"] == 1
    # HU-047: varias aseguradoras o todas menos una.
    assert giros.listar(cobrador, [aseguradora.pk, otra.pk])["total"] == 1
    assert giros.listar(cobrador, None, aseguradora_excluir=[aseguradora.pk])["total"] == 0

    comprobante = giros.detalle_giro(cobrador, giro.pk)
    assert comprobante["registrado_por"] == "Julián Castro"
    assert comprobante["aseguradora_detalle"]["nombre"] == "Seguros del Valle"
    assert comprobante["cuotas"][0]["poliza_numero"] == "GIR-1"
    assert comprobante["cuotas"][0]["recibos"] == [PagoCobro.objects.get().recibo.numero]
    assert comprobante["puede_anular"] is False
    assert giros.detalle_giro(admin, giro.pk)["puede_anular"] is True
    assert str(giro) == "GA-000001"
    assert str(giro.detalles.get()).endswith(f"del giro {giro.pk}")


def test_hu035_detalle_no_se_repite_ni_vale_cero(cobrador, aseguradora, mensual):
    pagar(cobrador, mensual, "100000")
    giro = girar(cobrador, aseguradora, todo=True)
    aplicacion = AplicacionPago.objects.get()
    with pytest.raises(IntegrityError), transaction.atomic():
        DetalleGiro.objects.create(giro=giro, aplicacion=aplicacion, valor=D("1"))
    with pytest.raises(IntegrityError), transaction.atomic():
        DetalleGiro.objects.create(
            giro=GiroAseguradora.objects.create(
                consecutivo=9, numero="GA-9", aseguradora=aseguradora, fecha=HOY, medio="otro"
            ),
            aplicacion=aplicacion,
            valor=D("0"),
        )


# --- gira neto en la aseguradora (HU-004 + D4) ----------------------------------------------


def test_hu035_gira_neto_en_la_aseguradora(admin, aseguradora):
    datos = {
        "nombre": aseguradora.nombre,
        "nit": aseguradora.nit,
        "gira_neto": True,
    }
    assert catalogos.actualizar_aseguradora(admin, aseguradora.pk, datos).gira_neto is True
    datos.pop("gira_neto")
    assert catalogos.actualizar_aseguradora(admin, aseguradora.pk, datos).gira_neto is True
    datos["gira_neto"] = None
    assert catalogos.actualizar_aseguradora(admin, aseguradora.pk, datos).gira_neto is True
    datos["gira_neto"] = False
    assert catalogos.actualizar_aseguradora(admin, aseguradora.pk, datos).gira_neto is False


# --- API ------------------------------------------------------------------------------------


def test_hu035_endpoints(cliente_de, cobrador, admin, usuario_asesor, aseguradora, mensual):
    pagar(cobrador, mensual, "100000")
    cobros_api, admin_api, asesor_api = (
        cliente_de(cobrador),
        cliente_de(admin),
        cliente_de(usuario_asesor),
    )

    resumen = cobros_api.get("/api/cobros/por-pagar")
    assert resumen.status_code == 200 and resumen.json()["totales"]["saldo"] == "100000.00"
    detalle = cobros_api.get(f"/api/cobros/por-pagar/{aseguradora.pk}")
    assert detalle.status_code == 200 and len(detalle.json()["cuotas"]) == 1
    assert cobros_api.get("/api/cobros/por-pagar/99999").status_code == 404
    assert asesor_api.get("/api/cobros/por-pagar").status_code == 403
    assert asesor_api.get("/api/cobros/giros").status_code == 403

    cuota_id = detalle.json()["cuotas"][0]["cuota_id"]
    cuerpo = {
        "aseguradora_id": aseguradora.pk,
        "medio": "transferencia",
        "referencia": "TRF-1",
        "cuotas": [{"cuota_id": cuota_id, "valor": "40000"}],
    }
    creado = cobros_api.post("/api/cobros/giros", json.dumps(cuerpo))
    assert creado.status_code == 201, creado.content
    giro = creado.json()
    assert (giro["numero"], giro["valor"], giro["puede_anular"]) == ("GA-000001", "40000.00", False)
    sin_ref = cobros_api.post("/api/cobros/giros", json.dumps({**cuerpo, "referencia": ""}))
    assert sin_ref.status_code == 422
    todo = {"aseguradora_id": aseguradora.pk, "medio": "otro", "referencia": "R", "todo": True}
    assert cobros_api.post("/api/cobros/giros", json.dumps(todo)).status_code == 201
    assert cobros_api.post("/api/cobros/giros", json.dumps(todo)).status_code == 409
    # Saldo en cero con dos decimales, como el resto de valores del API.
    saldo = cobros_api.get("/api/cobros/por-pagar").json()["resultados"][0]
    assert (saldo["recibido"], saldo["girado"], saldo["saldo"]) == (
        "100000.00",
        "100000.00",
        "0.00",
    )

    assert cobros_api.get("/api/cobros/giros").json()["total"] == 2
    assert cobros_api.get(f"/api/cobros/giros/{giro['id']}").status_code == 200
    assert cobros_api.get("/api/cobros/giros/99999").status_code == 404

    anular = f"/api/cobros/giros/{giro['id']}/anular"
    motivo = json.dumps({"motivo": "Transferencia devuelta"})
    assert cobros_api.post(anular, motivo).status_code == 403
    anulado = admin_api.post(anular, motivo)
    assert anulado.status_code == 200 and anulado.json()["estado"] == "anulado"
    assert admin_api.post(anular, motivo).status_code == 409

    aseg = admin_api.get(f"/api/aseguradoras/{aseguradora.pk}").json()
    assert aseg["gira_neto"] is False


def test_hu035_pago_de_amer_anterior_a_los_recibos(cobrador, aseguradora, mensual):
    """Un pago `amer` de HU-033 (sin recibo) también se debe; el giro parcial toma sólo la
    aplicación más antigua que lo cubre."""
    antiguo = PagoCobro.objects.create(
        poliza=mensual, valor=D("30000"), fecha=HOY - timedelta(days=9), medio="efectivo"
    )
    cuotas.aplicar(antiguo, antiguo.valor)
    pagar(cobrador, mensual, "50000")

    fila = giros.detalle(cobrador, aseguradora.pk)["cuotas"][0]
    assert fila["recibos"] == [PagoCobro.objects.get(recibo__isnull=False).recibo.numero]
    giro = girar(
        cobrador, aseguradora, cuotas=[{"cuota_id": fila["cuota_id"], "valor": D("20000")}]
    )

    assert [d.aplicacion.pago_id for d in giro.detalles.all()] == [antiguo.pk]
    assert giros._numero_de_recibo(antiguo) is None
