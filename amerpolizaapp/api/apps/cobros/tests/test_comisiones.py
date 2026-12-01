"""HU-036: comisiones por cobrar a las aseguradoras (design D2–D9). Datos ficticios."""

import json
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.cobros import comisiones, giros, recibos
from apps.cobros.models import AplicacionComision, GiroAseguradora, PagoComisionAseguradora
from apps.core.excepciones import AccesoNegado, ReglaDeNegocio
from apps.core.models import Bitacora
from apps.importacion import limpieza
from apps.polizas import cobros, cuotas
from apps.polizas.models import Cuota, PagoCobro, Poliza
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
    return crear_aseguradora(nombre="Seguros del Valle")


@pytest.fixture
def nueva_poliza(crear_poliza, crear_cliente_poliza, aseguradora):
    """Fábrica: póliza Mensual de 1.200.000 (12 cuotas de 100.000) con comisión bruta 150.000,
    retenciones 30.000 y comisión neta 120.000 (10.000 netos por cuota pagada)."""

    def _crear(numero, cliente="Constructora Andina SAS", neta="120000", bruta="150000", **extra):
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
        poliza.valor_comision = D(bruta)
        poliza.comision_neta = D(neta)
        poliza.save()
        cuotas.sincronizar(poliza)
        return poliza

    return _crear


@pytest.fixture
def mensual(nueva_poliza):
    return nueva_poliza("COM-1")


def pagar(usuario, poliza, valor, **datos):
    datos.setdefault("medio", "efectivo")
    return cobros.registrar_pago(usuario, poliza.pk, {"valor": D(valor), **datos})


def pagar_directo(usuario, poliza, valor, **datos):
    datos.setdefault("medio", "link_aseguradora")
    return pagar(usuario, poliza, valor, recibido_por="aseguradora", **datos)


def sin_dato(poliza, valor):
    """HU-039 D2: lo pagado en el sistema anterior."""
    anterior = PagoCobro.objects.create(
        poliza=poliza,
        valor=D(valor),
        fecha=HOY,
        recibido_por=PagoCobro.RecibidoPor.SIN_DATO,
        medio=PagoCobro.Medio.OTRO,
        referencia="Pagado en el sistema anterior",
    )
    cuotas.aplicar(anterior, anterior.valor)
    return anterior


def cuota(poliza, numero):
    return Cuota.objects.get(poliza=poliza, numero=numero)


def cobrar(usuario, aseguradora, **datos):
    datos.setdefault("medio", "transferencia")
    datos.setdefault("referencia", "CONS-0001")
    return comisiones.registrar(usuario, {"aseguradora_id": aseguradora.pk, **datos})


def fila_de(aseguradora):
    filas = comisiones.resumen(None)["resultados"]
    return next(f for f in filas if f["aseguradora_id"] == aseguradora.pk)


def saldos(aseguradora, **extra):
    return [
        (c["poliza_numero"], c["etiqueta"], c["por_cobrar"])
        for c in comisiones.detalle(None, aseguradora.pk, **extra)["cuotas"]
    ]


# --- causada (CA-1, D2) ---------------------------------------------------------------------


def test_hu036_ca1_causada_por_ambas_vias_y_resumen(cobrador, aseguradora, mensual, nueva_poliza):
    otra = nueva_poliza("COM-2", cliente="Lucía Méndez")
    pagar_directo(cobrador, mensual, "100000", fecha=HOY - timedelta(days=4))
    pagar(cobrador, otra, "50000")

    fila = fila_de(aseguradora)
    assert (fila["causada"], fila["cobrada"], fila["por_cobrar"]) == (
        D("15000"),
        D(0),
        D("15000"),
    )
    assert (fila["cuotas"], fila["desde"], fila["cobrado_de_mas"]) == (
        2,
        HOY - timedelta(days=4),
        D(0),
    )
    detalle = comisiones.detalle(None, aseguradora.pk)
    primera = detalle["cuotas"][0]
    assert (primera["poliza_numero"], primera["etiqueta"], primera["cliente"]) == (
        "COM-1",
        "1/12",
        "Constructora Andina SAS",
    )
    assert (primera["pagado"], primera["bruta"], primera["retenciones"], primera["causada"]) == (
        D("100000"),
        D("12500"),
        D("2500"),
        D("10000"),
    )
    assert primera["vias"] == ["Aseguradora directo"]
    assert detalle["cuotas"][1]["vias"] == ["AMER"]
    assert detalle["totales"]["saldo"] == D("15000") and detalle["puede_registrar"] is True
    totales = comisiones.resumen(None)["totales"]
    assert (totales["causada"], totales["cuotas"]) == (D("15000"), 2)


def test_hu036_ca1_sin_dato_no_causa_comision(cobrador, aseguradora, mensual, crear_aseguradora):
    sin_dato(mensual, "300000")
    assert comisiones.resumen(None)["resultados"] == []

    # Póliza importada: lo que se pague en la aplicación sí causa, sólo por lo suyo.
    pagar_directo(cobrador, mensual, "100000")
    assert saldos(aseguradora) == [("COM-1", "4/12", D("10000"))]


def test_hu036_causada_telescopica_sin_diferencias_de_un_peso(cobrador, aseguradora, nueva_poliza):
    poliza = nueva_poliza("COM-T", neta="100000", bruta="100000")
    pagar(cobrador, poliza, "50000")
    assert saldos(aseguradora) == [("COM-T", "1/12", D("4167"))]
    pagar(cobrador, poliza, "50000")
    assert saldos(aseguradora) == [("COM-T", "1/12", D("8333"))]

    pagar_directo(cobrador, poliza, "1100000")

    valores = [c[2] for c in saldos(aseguradora)]
    assert len(valores) == 12 and sum(valores) == D("100000")
    assert set(valores) == {D("8333"), D("8334")}


def test_hu036_recibo_anulado_antes_de_cobrar_resta_lo_causado(
    cobrador, admin, aseguradora, mensual
):
    pago = pagar(cobrador, mensual, "100000")
    pagar(cobrador, mensual, "100000")
    recibos.anular(admin, pago.recibo_id, "Recibo emitido a otro cliente")

    # El reverso devuelve la cuota 1 a cero; la 2 queda con su pago.
    assert saldos(aseguradora) == [("COM-1", "2/12", D("10000"))]


def test_hu036_poliza_sin_total_no_causa(cobrador, aseguradora, mensual):
    pagar(cobrador, mensual, "100000")
    Poliza.objects.filter(pk=mensual.pk).update(total_pagar=D(0))
    assert comisiones.resumen(None)["resultados"] == []


# --- giro neto (D3, D5) ---------------------------------------------------------------------


def test_hu036_giro_neto_cuenta_como_cobrado_y_su_anulacion_lo_devuelve(
    cobrador, admin, aseguradora, mensual
):
    aseguradora.gira_neto = True
    aseguradora.save()
    pagar(cobrador, mensual, "120000")
    giro = giros.registrar(
        cobrador,
        {"aseguradora_id": aseguradora.pk, "todo": True, "medio": "otro", "referencia": "T"},
    )

    fila = fila_de(aseguradora)
    assert (fila["causada"], fila["cobrada"], fila["cobrada_giros"], fila["por_cobrar"]) == (
        D("12000"),
        D("12000"),
        D("12000"),
        D(0),
    )
    assert saldos(aseguradora) == []
    saldadas = comisiones.detalle(None, aseguradora.pk, saldadas=True)["cuotas"]
    assert [c["cobrada_giros"] for c in saldadas] == [D("10000"), D("2000")]
    with pytest.raises(ReglaDeNegocio):
        cobrar(admin, aseguradora, todo=True)

    giros.anular(admin, giro.pk, "Transferencia devuelta por el banco")

    assert fila_de(aseguradora)["por_cobrar"] == D("12000")


def test_hu036_recibo_anulado_despues_del_giro_neto_queda_neto_al_girar_de_nuevo(
    cobrador, admin, aseguradora, mensual, nueva_poliza
):
    aseguradora.gira_neto = True
    aseguradora.save()
    pago = pagar(cobrador, mensual, "100000")
    girar = {"aseguradora_id": aseguradora.pk, "todo": True, "medio": "otro", "referencia": "T"}
    giros.registrar(cobrador, girar)
    recibos.anular(admin, pago.recibo_id, "Cheque devuelto por el banco")
    assert saldos(aseguradora) == [("COM-1", "1/12", D("-10000"))]

    # El giro siguiente descuenta el saldo a favor con su comisión negativa: todo cuadra solo.
    pagar(cobrador, nueva_poliza("COM-2"), "200000")
    giros.registrar(cobrador, girar)

    assert fila_de(aseguradora)["por_cobrar"] == D(0)
    assert saldos(aseguradora) == []


# --- registrar (CA-3, D4) -------------------------------------------------------------------


def test_hu036_ca3_pago_parcial_de_una_cuota(admin, cobrador, aseguradora, mensual):
    pagar_directo(cobrador, mensual, "100000")
    c1 = cuota(mensual, 1)

    pago = cobrar(
        admin,
        aseguradora,
        cuotas=[{"cuota_id": c1.pk, "valor": D("4000")}],
        retenciones=D("440"),
        observacion="  Consignación   de junio ",
        fecha=HOY - timedelta(days=1),
    )

    assert (pago.numero, pago.valor, pago.retenciones, pago.medio) == (
        "PC-000001",
        D("4000"),
        D("440"),
        "transferencia",
    )
    assert pago.observacion == "Consignación de junio"
    fila = comisiones.detalle(None, aseguradora.pk)["cuotas"][0]
    assert (fila["cobrada_pagos"], fila["por_cobrar"]) == (D("4000"), D("6000"))
    evento = Bitacora.objects.get(
        entidad="cobros.PagoComisionAseguradora", entidad_id=str(pago.pk), accion="crear"
    )
    assert evento.resumen == (
        "Registró el pago de comisiones PC-000001 de Seguros del Valle por $ 4.000 (1 cuota)"
    )
    # Sin valor: todo el saldo de la cuota.
    segundo = cobrar(admin, aseguradora, cuotas=[{"cuota_id": c1.pk}])
    assert segundo.valor == D("6000") and segundo.numero == "PC-000002"
    assert saldos(aseguradora) == []


def test_hu036_ca3_todo_con_valor_menor_de_lo_mas_antiguo(
    admin, cobrador, aseguradora, mensual, nueva_poliza
):
    otra = nueva_poliza("COM-2")
    pagar(cobrador, otra, "50000")
    pagar_directo(cobrador, mensual, "100000", fecha=HOY - timedelta(days=5))
    tercera = nueva_poliza("COM-3")
    pagar(cobrador, tercera, "100000")  # no le alcanza: queda completa por cobrar

    pago = cobrar(admin, aseguradora, todo=True, valor=D("12000"))

    assert pago.valor == D("12000")
    aplicado = dict(pago.aplicaciones.values_list("cuota_id", "valor"))
    assert aplicado == {cuota(mensual, 1).pk: D("10000"), cuota(otra, 1).pk: D("2000")}
    assert saldos(aseguradora) == [("COM-2", "1/12", D("3000")), ("COM-3", "1/12", D("10000"))]


def test_hu036_todo_lo_pendiente_y_nada_dos_veces(admin, cobrador, aseguradora, mensual):
    pagar(cobrador, mensual, "250000")

    pago = cobrar(admin, aseguradora, todo=True)

    assert pago.valor == D("25000") and pago.aplicaciones.count() == 3
    assert fila_de(aseguradora)["por_cobrar"] == D(0)
    with pytest.raises(ReglaDeNegocio) as error:
        cobrar(admin, aseguradora, todo=True)
    assert error.value.codigo == "pago_comision_sin_saldo"


def test_hu036_cobrado_de_mas_se_descuenta_del_pago_siguiente(
    admin, cobrador, aseguradora, mensual, nueva_poliza
):
    pago = pagar(cobrador, mensual, "100000")
    cobrar(admin, aseguradora, todo=True)
    recibos.anular(admin, pago.recibo_id, "Cheque devuelto por el banco")

    detalle = comisiones.detalle(None, aseguradora.pk)
    assert [(c["por_cobrar"], c["cobrado_de_mas"]) for c in detalle["cuotas"]] == [
        (D("-10000"), True)
    ]
    assert detalle["puede_registrar"] is False
    assert fila_de(aseguradora)["cobrado_de_mas"] == D("-10000")
    with pytest.raises(ReglaDeNegocio):
        cobrar(admin, aseguradora, todo=True)

    otra = nueva_poliza("COM-2")
    pagar(cobrador, otra, "150000")
    assert fila_de(aseguradora)["por_cobrar"] == D("5000")
    with pytest.raises(ValidationError) as error:
        cobrar(admin, aseguradora, todo=True, valor=D("5001"))
    assert error.value.message_dict["valor"] == [
        "El valor recibido debe ser mayor que cero y no mayor que $ 5.000"
    ]

    siguiente = cobrar(admin, aseguradora, todo=True)

    assert siguiente.valor == D("5000")
    assert sorted(siguiente.aplicaciones.values_list("valor", flat=True)) == [
        D("-10000"),
        D("5000"),
        D("10000"),
    ]
    comprobante = comisiones.detalle_pago(admin, siguiente.pk)
    assert comprobante["cobrado_de_mas"] == D("-10000")
    assert fila_de(aseguradora)["por_cobrar"] == D(0)


def test_hu036_todo_con_valor_y_cobrado_de_mas(admin, cobrador, aseguradora, mensual, nueva_poliza):
    pago = pagar(cobrador, mensual, "100000")
    cobrar(admin, aseguradora, todo=True)
    recibos.anular(admin, pago.recibo_id, "Cheque devuelto por el banco")
    pagar(cobrador, nueva_poliza("COM-2"), "300000")  # 30.000 causados, saldo 20.000

    siguiente = cobrar(admin, aseguradora, todo=True, valor=D("15000"))

    assert siguiente.valor == D("15000")
    assert fila_de(aseguradora)["por_cobrar"] == D("5000")


@pytest.mark.parametrize(
    ("datos", "campo"),
    [
        ({"fecha": HOY + timedelta(days=1)}, "fecha"),
        ({"medio": "bitcoin"}, "medio"),
        ({"referencia": "   "}, "referencia"),
        ({"retenciones": D("-1")}, "retenciones"),
        ({"cuotas": []}, "cuotas"),
        ({"valor_item": D("10001")}, "cuotas"),
        ({"valor_item": D("0")}, "cuotas"),
        ({"duplicada": True}, "cuotas"),
        ({"sin_saldo": True}, "cuotas"),
        ({"todo": True, "valor": D("0")}, "valor"),
        ({"todo": True, "valor": D("10001")}, "valor"),
    ],
)
def test_hu036_validaciones_del_pago(admin, cobrador, aseguradora, mensual, datos, campo):
    pagar(cobrador, mensual, "100000")
    item = {"cuota_id": cuota(mensual, 1).pk}
    if "valor_item" in datos:
        item["valor"] = datos.pop("valor_item")
    if datos.pop("duplicada", False):
        datos["cuotas"] = [item, item]
    if datos.pop("sin_saldo", False):
        datos["cuotas"] = [{"cuota_id": cuota(mensual, 2).pk}]
    if not datos.get("todo"):
        datos.setdefault("cuotas", [item])

    with pytest.raises(ValidationError) as error:
        cobrar(admin, aseguradora, **datos)

    assert campo in error.value.message_dict
    assert not PagoComisionAseguradora.objects.exists()


def test_hu036_aseguradora_inexistente_cuota_ajena_y_permiso(
    admin, cobrador, aseguradora, mensual, nueva_poliza, crear_aseguradora
):
    with pytest.raises(ValidationError) as error:
        comisiones.registrar(admin, {"aseguradora_id": None, "todo": True})
    assert "aseguradora_id" in error.value.message_dict
    with pytest.raises(AccesoNegado):
        cobrar(cobrador, aseguradora, todo=True)
    ajena = nueva_poliza("OTRA-1", aseguradora=crear_aseguradora(nombre="Previsora Andina"))
    pagar(cobrador, mensual, "100000")
    pagar(cobrador, ajena, "100000")
    with pytest.raises(ValidationError):
        cobrar(admin, aseguradora, cuotas=[{"cuota_id": cuota(ajena, 1).pk}])
    nombres = [f["aseguradora"] for f in comisiones.resumen(None)["resultados"]]
    assert sorted(nombres) == ["Previsora Andina", "Seguros del Valle"]


# --- anular (D6) ----------------------------------------------------------------------------


def test_hu036_anular_pago_de_comisiones(admin, cobrador, aseguradora, mensual):
    pagar(cobrador, mensual, "100000")
    pago = cobrar(admin, aseguradora, todo=True)
    with pytest.raises(AccesoNegado):
        comisiones.anular(cobrador, pago.pk, "Consignación de otra agencia")
    with pytest.raises(ValidationError):
        comisiones.anular(admin, pago.pk, "corto")

    comisiones.anular(admin, pago.pk, "  Consignación   de otra agencia ")

    pago.refresh_from_db()
    assert pago.estado == PagoComisionAseguradora.Estado.ANULADO
    assert (pago.motivo_anulacion, pago.anulado_por) == ("Consignación de otra agencia", admin)
    assert fila_de(aseguradora)["por_cobrar"] == D("10000")
    comprobante = comisiones.detalle_pago(admin, pago.pk)
    assert comprobante["estado_texto"] == "Anulado" and comprobante["puede_anular"] is False
    assert comprobante["anulado_por"] == admin.nombre
    evento = Bitacora.objects.get(
        entidad="cobros.PagoComisionAseguradora", entidad_id=str(pago.pk), accion="cambiar_estado"
    )
    assert (
        evento.resumen == f"Anuló el pago de comisiones {pago.numero}: Consignación de otra agencia"
    )
    with pytest.raises(ReglaDeNegocio) as error:
        comisiones.anular(admin, pago.pk, "Otra vez lo mismo")
    assert error.value.codigo == "pago_comision_anulado"
    assert cobrar(admin, aseguradora, todo=True).valor == D("10000")


# --- consulta -------------------------------------------------------------------------------


def test_hu036_listado_y_comprobante(admin, cobrador, aseguradora, mensual, crear_aseguradora):
    otra = crear_aseguradora(nombre="Previsora Andina")
    pagar(cobrador, mensual, "100000")
    pago = cobrar(admin, aseguradora, todo=True, medio="cheque")

    pagina = comisiones.listar(admin, None)
    assert pagina["total"] == 1 and pagina["aseguradoras"] == [
        {"id": aseguradora.pk, "nombre": "Seguros del Valle"}
    ]
    assert pagina["resultados"][0]["medio_texto"] == "Cheque"
    assert comisiones.listar(admin, otra.pk)["total"] == 0
    assert comisiones.listar(admin, None, pagina=9, tam=0)["pagina"] == 1
    # HU-047: varias aseguradoras o todas menos una.
    assert comisiones.listar(admin, [aseguradora.pk, otra.pk])["total"] == 1
    assert comisiones.listar(admin, None, aseguradora_excluir=[aseguradora.pk])["total"] == 0

    comprobante = comisiones.detalle_pago(admin, pago.pk)
    assert comprobante["registrado_por"] == admin.nombre
    assert comprobante["aseguradora_detalle"]["nombre"] == "Seguros del Valle"
    assert [(c["poliza_numero"], c["etiqueta"], c["valor"]) for c in comprobante["cuotas"]] == [
        ("COM-1", "1/12", D("10000"))
    ]
    assert comprobante["puede_anular"] is True
    assert str(pago) == "PC-000001"
    assert str(pago.aplicaciones.get()).endswith(f"del pago de comisiones {pago.pk}")


def test_hu036_aplicacion_no_se_repite_ni_vale_cero(admin, cobrador, aseguradora, mensual):
    pagar(cobrador, mensual, "100000")
    pago = cobrar(admin, aseguradora, todo=True)
    c1 = cuota(mensual, 1)
    with pytest.raises(IntegrityError), transaction.atomic():
        AplicacionComision.objects.create(pago=pago, cuota=c1, valor=D("1"))
    with pytest.raises(IntegrityError), transaction.atomic():
        AplicacionComision.objects.create(pago=pago, cuota=cuota(mensual, 2), valor=D("0"))


def test_hu036_limpieza_borra_giros_y_pagos_de_comisiones(admin, cobrador, aseguradora, mensual):
    pagar(cobrador, mensual, "100000")
    giros.registrar(
        cobrador,
        {"aseguradora_id": aseguradora.pk, "todo": True, "medio": "otro", "referencia": "T"},
    )
    cobrar(admin, aseguradora, todo=True)

    resultado = limpieza.limpiar()

    assert resultado["pagos de comisiones"] == 1 and resultado["giros a aseguradoras"] == 1
    assert resultado["recibos de caja"] == 1
    assert not PagoComisionAseguradora.objects.exists()
    assert not GiroAseguradora.objects.exists() and not Poliza.objects.exists()


# --- API ------------------------------------------------------------------------------------


def test_hu036_endpoints(cliente_de, cobrador, admin, usuario_asesor, aseguradora, mensual):
    pagar(cobrador, mensual, "100000")
    admin_api, cobros_api, asesor_api = (
        cliente_de(admin),
        cliente_de(cobrador),
        cliente_de(usuario_asesor),
    )

    resumen = admin_api.get("/api/cobros/comisiones-por-cobrar")
    assert resumen.status_code == 200
    assert resumen.json()["totales"]["por_cobrar"] == "10000.00"
    url = f"/api/cobros/comisiones-por-cobrar/{aseguradora.pk}"
    detalle = admin_api.get(url)
    assert detalle.status_code == 200 and len(detalle.json()["cuotas"]) == 1
    assert admin_api.get("/api/cobros/comisiones-por-cobrar/99999").status_code == 404
    for api in (cobros_api, asesor_api):
        assert api.get("/api/cobros/comisiones-por-cobrar").status_code == 403
        assert api.get("/api/cobros/pagos-comision").status_code == 403

    cuota_id = detalle.json()["cuotas"][0]["cuota_id"]
    cuerpo = {
        "aseguradora_id": aseguradora.pk,
        "medio": "transferencia",
        "referencia": "CONS-1",
        "retenciones": "400",
        "cuotas": [{"cuota_id": cuota_id, "valor": "4000"}],
    }
    assert cobros_api.post("/api/cobros/pagos-comision", json.dumps(cuerpo)).status_code == 403
    creado = admin_api.post("/api/cobros/pagos-comision", json.dumps(cuerpo))
    assert creado.status_code == 201, creado.content
    pago = creado.json()
    assert (pago["numero"], pago["valor"], pago["retenciones"], pago["puede_anular"]) == (
        "PC-000001",
        "4000.00",
        "400.00",
        True,
    )
    sin_ref = admin_api.post("/api/cobros/pagos-comision", json.dumps({**cuerpo, "referencia": ""}))
    assert sin_ref.status_code == 422
    todo = {"aseguradora_id": aseguradora.pk, "medio": "otro", "referencia": "R", "todo": True}
    assert admin_api.post("/api/cobros/pagos-comision", json.dumps(todo)).status_code == 201
    assert admin_api.post("/api/cobros/pagos-comision", json.dumps(todo)).status_code == 409
    fila = admin_api.get("/api/cobros/comisiones-por-cobrar").json()["resultados"][0]
    assert (fila["causada"], fila["cobrada"], fila["por_cobrar"]) == (
        "10000.00",
        "10000.00",
        "0.00",
    )
    assert admin_api.get(url).json()["cuotas"] == []
    assert len(admin_api.get(f"{url}?saldadas=true").json()["cuotas"]) == 1

    assert admin_api.get("/api/cobros/pagos-comision").json()["total"] == 2
    filtrado = admin_api.get(f"/api/cobros/pagos-comision?aseguradora_excluir={aseguradora.pk}")
    assert filtrado.status_code == 200 and filtrado.json()["total"] == 0
    assert admin_api.get("/api/cobros/pagos-comision?aseguradora=0").status_code == 422
    assert admin_api.get(f"/api/cobros/pagos-comision/{pago['id']}").status_code == 200
    assert admin_api.get("/api/cobros/pagos-comision/99999").status_code == 404
    assert cobros_api.get(f"/api/cobros/pagos-comision/{pago['id']}").status_code == 403

    anular = f"/api/cobros/pagos-comision/{pago['id']}/anular"
    motivo = json.dumps({"motivo": "Consignación de otra agencia"})
    assert cobros_api.post(anular, motivo).status_code == 403
    anulado = admin_api.post(anular, motivo)
    assert anulado.status_code == 200 and anulado.json()["estado"] == "anulado"
    assert admin_api.post(anular, motivo).status_code == 409
