"""HU-034: recibos de caja, anulación con reverso y cuadre de caja (design D1–D9)."""

import json
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Sum

from apps.cobros import caja, recibos
from apps.cobros.models import CuadreCaja, ReciboCaja
from apps.core.excepciones import AccesoNegado, ReglaDeNegocio
from apps.core.models import Bitacora
from apps.polizas import cobros, cuotas
from apps.polizas.models import AplicacionPago, Cuota, PagoCobro, Poliza
from apps.sedes.models import Sede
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
def mensual(crear_poliza, crear_cliente_poliza):
    """Póliza Mensual de 1.200.000 (12 cuotas de 100.000) que empezó hace 10 días."""
    cliente = crear_cliente_poliza(nombre="Constructora Andina SAS", documento="900.123.456-7")
    poliza = crear_poliza(numero="REC-1", inicio=-10, fin=355, cliente=cliente)
    poliza.periodicidad = P.MENSUAL
    poliza.total_pagar = D("1200000")
    poliza.save()
    cuotas.sincronizar(poliza)
    return poliza


def pagar(usuario, poliza, valor, **datos):
    return cobros.registrar_pago(usuario, poliza.pk, {"valor": D(valor), **datos})


def sede(nombre, principal=False):
    return Sede.objects.create(
        nombre=nombre,
        correo=f"{nombre.lower()}@amerseguros.com",
        telefono="+57 (608) 700 2000",
        direccion="Calle 10 # 5-20",
        ciudad=nombre,
        es_principal=principal,
    )


def consistente(poliza):
    """HU-033 D4: `valor_pagado` = Σ aplicaciones de la cuota (también con reversos)."""
    for cuota in Cuota.objects.filter(poliza=poliza):
        suma = AplicacionPago.objects.filter(cuota=cuota).aggregate(t=Sum("valor"))["t"] or D(0)
        assert cuota.valor_pagado == suma, cuota


# --- emisión (CA-1, CA-2, D2, D3) -----------------------------------------------------------


def test_hu034_ca1_pago_recibido_por_amer_emite_recibo(cobrador, mensual):
    pago = pagar(cobrador, mensual, "150000", medio="efectivo", referencia="Caja 1")

    recibo = pago.recibo
    assert recibo is not None
    assert recibo.numero == f"RC{recibo.sede_id:02d}-000001"
    assert (recibo.sede, recibo.fecha) == (cobrador.sede, HOY)
    assert recibo.cliente_id == mensual.cliente_id
    assert (recibo.valor, recibo.medio, recibo.referencia) == (D("150000"), "efectivo", "Caja 1")
    assert recibo.estado == ReciboCaja.Estado.EMITIDO and recibo.cuadre is None
    evento = Bitacora.objects.get(entidad="cobros.ReciboCaja", entidad_id=str(recibo.pk))
    assert evento.resumen == f"Emitió el recibo {recibo.numero} por $ 150.000"

    detalle = recibos.detalle(cobrador, recibo.pk)
    assert detalle["cliente"] == "Constructora Andina SAS"
    assert detalle["sede_detalle"]["nombre"] == "Duitama"
    [linea] = detalle["pagos"]
    assert linea["poliza_numero"] == "REC-1"
    assert [(c["etiqueta"], c["valor"]) for c in linea["cuotas"]] == [
        ("1/12", D("100000")),
        ("2/12", D("50000")),
    ]
    assert detalle["puede_anular"] is True  # HU-049: Cobros también anula recibos
    assert recibos.detalle(cobrador, recibo.pk)["emitido_por"] == "Julián Castro"


def test_hu034_ca2_pago_directo_a_la_aseguradora_no_tiene_recibo(cobrador, mensual):
    pago = pagar(cobrador, mensual, "100000", recibido_por="aseguradora", medio="link_aseguradora")

    assert pago.recibo is None
    assert ReciboCaja.objects.count() == 0
    assert caja.caja(cobrador)["recibos"] == []


def test_hu034_d2_consecutivo_por_sede(cobrador, crear_usuario, mensual):
    tunja = sede("Tunja")
    cajera_tunja = crear_usuario(
        correo="cajera.tunja@amerseguros.com", rol=Usuario.Rol.COBROS, sede=tunja
    )
    a = pagar(cobrador, mensual, "10000").recibo
    b = pagar(cobrador, mensual, "10000").recibo
    c = pagar(cajera_tunja, mensual, "10000").recibo

    assert (a.consecutivo, b.consecutivo, c.consecutivo) == (1, 2, 1)
    assert c.numero == f"RC{tunja.pk:02d}-000001" and c.sede == tunja
    with pytest.raises(IntegrityError), transaction.atomic():
        ReciboCaja.objects.create(
            sede=a.sede, consecutivo=1, numero="X", fecha=HOY, cliente=a.cliente, medio="otro"
        )


def test_hu034_d3_sede_de_la_poliza_o_la_principal(crear_usuario, mensual):
    sin_sede = crear_usuario(correo="sin.sede@amerseguros.com", sede=None)
    tunja = sede("Tunja")
    assert recibos.sede_para(sin_sede, mensual).nombre == "Duitama"  # la principal
    mensual.sede = tunja
    assert recibos.sede_para(sin_sede, mensual) == tunja
    mensual.sede = None
    Sede.objects.all().delete()
    with pytest.raises(ReglaDeNegocio) as error:
        recibos.sede_para(sin_sede, mensual)
    assert error.value.codigo == "sin_sede"


def test_hu034_reverso_no_se_vuelve_a_aplicar(cobrador, admin, mensual):
    pago = pagar(cobrador, mensual, "150000")
    recibos.anular(admin, pago.recibo_id, "Error de digitación del cajero")

    assert list(cuotas.pagos_sin_aplicar(mensual)) == []
    assert not cuotas.polizas_con_pagos_sin_aplicar().filter(poliza_id=mensual.pk).exists()
    assert cuotas.asegurar(mensual).pagos_aplicados == 0


# --- anulación (CA-4, D5) -------------------------------------------------------------------


def test_hu034_ca4_anular_revierte_el_pago_en_las_cuotas(cobrador, admin, mensual):
    antes = cobros.estado_de_cobro(mensual).saldo
    pago = pagar(cobrador, mensual, "150000", medio="efectivo")

    recibo = recibos.anular(admin, pago.recibo_id, "  Cliente pagó   con cheque devuelto ")

    assert recibo.estado == ReciboCaja.Estado.ANULADO
    assert recibo.motivo_anulacion == "Cliente pagó con cheque devuelto"
    assert recibo.anulado_por == admin and recibo.anulado_en is not None
    reverso = PagoCobro.objects.get(reversa_de=pago)
    assert reverso.valor == D("-150000") and reverso.recibido_por == "amer"
    assert reverso.medio == "efectivo" and reverso.recibo is None
    assert reverso.referencia == f"Anulación {recibo.numero}"
    assert sorted(a.valor for a in reverso.aplicaciones.all()) == [D("-100000"), D("-50000")]
    # El pago original no cambia; las cuotas recuperan su saldo; todo suma neto.
    pago.refresh_from_db()
    assert pago.valor == D("150000")
    assert cobros.estado_de_cobro(mensual).saldo == antes
    assert cobros.estado_de_cobro(mensual).pagado == D("0")
    assert set(Cuota.objects.filter(poliza=mensual).values_list("valor_pagado", flat=True)) == {
        D("0")
    }
    consistente(mensual)
    eventos = Bitacora.objects.filter(entidad="polizas.Poliza", entidad_id=str(mensual.pk))
    assert eventos.filter(resumen__startswith="Anuló el pago de $ 150.000").exists()
    anulacion = Bitacora.objects.get(
        entidad="cobros.ReciboCaja", accion=Bitacora.Accion.CAMBIAR_ESTADO
    )
    assert anulacion.resumen.startswith(f"Anuló el recibo {recibo.numero}")
    # Se puede volver a cobrar.
    pagar(cobrador, mensual, "1200000")
    assert cobros.estado_de_cobro(mensual).saldo == 0


def test_hu034_ca4_no_se_anula_dos_veces_ni_sin_motivo(cobrador, admin, mensual):
    pago = pagar(cobrador, mensual, "100000")
    with pytest.raises(ValidationError) as error:
        recibos.anular(admin, pago.recibo_id, "corto")
    assert "motivo" in error.value.message_dict
    recibos.anular(admin, pago.recibo_id, "Recibo duplicado por error")
    with pytest.raises(ReglaDeNegocio) as error:
        recibos.anular(admin, pago.recibo_id, "Recibo duplicado por error")
    assert error.value.codigo == "recibo_anulado"
    assert PagoCobro.objects.filter(reversa_de=pago).count() == 1


def test_hu049_cobros_anula_y_el_tecnico_no(cobrador, mensual, usuario_tecnico):
    """HU-034 D7 + HU-049: anulan el Administrador y Cobros; el Técnico sólo registra pagos."""
    pago = pagar(usuario_tecnico, mensual, "100000")
    with pytest.raises(AccesoNegado):
        recibos.anular(usuario_tecnico, pago.recibo_id, "Recibo duplicado por error")
    assert ReciboCaja.objects.get(pk=pago.recibo_id).estado == ReciboCaja.Estado.EMITIDO

    recibos.anular(cobrador, pago.recibo_id, "Recibo duplicado por error")
    assert ReciboCaja.objects.get(pk=pago.recibo_id).estado == ReciboCaja.Estado.ANULADO


def test_hu034_d5_integridad_del_signo(cobrador, mensual):
    pago = pagar(cobrador, mensual, "100000")
    with pytest.raises(ValidationError):
        PagoCobro(poliza=mensual, valor=D("-1"), fecha=HOY).full_clean()
    with pytest.raises(ValidationError):
        PagoCobro(poliza=mensual, valor=D("5"), fecha=HOY, reversa_de=pago).full_clean()
    with pytest.raises(IntegrityError), transaction.atomic():
        PagoCobro.objects.create(poliza=mensual, valor=D("-5"), fecha=HOY)
    with pytest.raises(IntegrityError), transaction.atomic():
        AplicacionPago.objects.create(
            pago=pago, cuota=Cuota.objects.filter(poliza=mensual).last(), valor=D("0")
        )


def test_hu034_d5_sincronizar_conserva_la_cuota_revertida(cobrador, admin, mensual):
    pago = pagar(cobrador, mensual, "100000")
    recibos.anular(admin, pago.recibo_id, "Recibo emitido a otro cliente")
    primera = Cuota.objects.get(poliza=mensual, numero=1)
    assert primera.valor_pagado == 0

    cobros.cambiar_periodicidad(admin, mensual.pk, P.TRIMESTRAL)

    primera.refresh_from_db()  # sigue: tiene la historia del pago y su reverso
    assert primera.valor == D("100000") and primera.aplicaciones.count() == 2
    plan = Cuota.objects.filter(poliza=mensual)
    assert sum(c.valor for c in plan) == D("1200000")
    consistente(mensual)


# --- caja y cuadre (CA-3, D6) ---------------------------------------------------------------


def test_hu034_ca3_cierre_de_caja_con_faltante(cobrador, mensual):
    pagar(cobrador, mensual, "200000", medio="efectivo")
    pagar(cobrador, mensual, "300000", medio="transferencia")
    pagar(cobrador, mensual, "50000", recibido_por="aseguradora", medio="link_aseguradora")

    abierta = caja.caja(cobrador)
    assert abierta["estado"] == "Abierta" and abierta["puede_cerrar"] is True
    assert len(abierta["recibos"]) == 2
    assert abierta["efectivo_esperado"] == D("200000")
    assert abierta["total_recibido"] == D("500000")
    assert {m["medio"]: m["neto"] for m in abierta["por_medio"]} == {
        "efectivo": D("200000"),
        "transferencia": D("300000"),
    }

    with pytest.raises(ValidationError) as error:
        caja.cerrar(cobrador, {"efectivo_contado": D("190000")})
    assert "observacion" in error.value.message_dict
    cuadre = caja.cerrar(
        cobrador, {"efectivo_contado": D("190000"), "observacion": "Faltó un billete"}
    )

    assert (cuadre.fecha, cuadre.efectivo_esperado, cuadre.diferencia) == (
        HOY,
        D("200000"),
        D("-10000"),
    )
    assert ReciboCaja.objects.filter(cuadre=cuadre).count() == 2
    assert caja.caja(cobrador)["recibos"] == []
    detalle = caja.detalle_cuadre(cobrador, cuadre.pk)
    assert detalle["estado"] == "Cerrado" and detalle["total_neto"] == D("500000")
    assert {m["medio"]: D(m["recibido"]) for m in detalle["por_medio"]} == {
        "efectivo": D("200000"),
        "transferencia": D("300000"),
    }
    evento = Bitacora.objects.get(entidad="cobros.CuadreCaja")
    assert evento.resumen == "Cerró la caja de Duitama del 15/06/2026 · diferencia −$ 10.000"
    assert caja.listar_cuadres(cobrador, None)["total"] == 1


def test_hu034_ca3_una_caja_por_dia_y_sin_movimientos(cobrador, mensual):
    with pytest.raises(ReglaDeNegocio) as error:
        caja.cerrar(cobrador, {"efectivo_contado": D("0")})
    assert error.value.codigo == "caja_sin_movimientos"
    pagar(cobrador, mensual, "100000", medio="transferencia")
    with pytest.raises(ValidationError):
        caja.cerrar(cobrador, {"efectivo_contado": None})
    caja.cerrar(cobrador, {"efectivo_contado": D("0")})
    pagar(cobrador, mensual, "100000", medio="transferencia")
    abierta = caja.caja(cobrador)
    assert abierta["cerrada_hoy_id"] is not None and abierta["puede_cerrar"] is False
    with pytest.raises(ReglaDeNegocio) as error:
        caja.cerrar(cobrador, {"efectivo_contado": D("0")})
    assert error.value.codigo == "caja_cerrada_hoy"


def test_hu034_ca4_anulado_antes_del_cierre_no_suma(cobrador, admin, mensual):
    pago = pagar(cobrador, mensual, "100000", medio="efectivo")
    pagar(cobrador, mensual, "40000", medio="efectivo")
    recibos.anular(admin, pago.recibo_id, "Recibo emitido por error")

    abierta = caja.caja(cobrador)
    assert len(abierta["recibos"]) == 2  # el anulado se lista
    assert abierta["efectivo_esperado"] == D("40000")
    cuadre = caja.cerrar(cobrador, {"efectivo_contado": D("40000")})
    assert cuadre.diferencia == 0 and cuadre.total_anulado == 0
    assert ReciboCaja.objects.filter(cuadre=cuadre).count() == 2


def test_hu034_ca4_anulacion_despues_del_cierre_va_al_cuadre_siguiente(
    cobrador, admin, mensual, monkeypatch
):
    pago = pagar(cobrador, mensual, "100000", medio="efectivo")
    primero = caja.cerrar(cobrador, {"efectivo_contado": D("100000")})

    recibos.anular(admin, pago.recibo_id, "Consignación rechazada por el banco")

    primero.refresh_from_db()
    assert primero.efectivo_esperado == D("100000")  # el cuadre cerrado no cambia
    abierta = caja.caja(cobrador)
    assert [a["numero"] for a in abierta["anulaciones"]] == [pago.recibo.numero]
    assert abierta["efectivo_esperado"] == D("-100000")
    assert abierta["puede_cerrar"] is False  # ya se cerró hoy

    from apps.polizas import services

    monkeypatch.setattr(services, "hoy", lambda: HOY + timedelta(days=1))
    pagar(cobrador, mensual, "30000", medio="efectivo")
    segundo = caja.cerrar(
        cobrador, {"efectivo_contado": D("0"), "observacion": "Devolución al cliente"}
    )
    assert segundo.total_anulado == D("100000") and segundo.total_recibido == D("30000")
    assert segundo.efectivo_esperado == D("-70000") and segundo.diferencia == D("70000")
    recibo = ReciboCaja.objects.get(pk=pago.recibo_id)
    assert (recibo.cuadre, recibo.cuadre_anulacion) == (primero, segundo)
    assert [a["numero"] for a in caja.detalle_cuadre(cobrador, segundo.pk)["anulaciones"]] == [
        recibo.numero
    ]
    assert caja.caja(cobrador)["anulaciones"] == []


def test_hu034_caja_de_otra_sede_y_sede_invalida(cobrador, crear_usuario, mensual):
    tunja = sede("Tunja")
    cajera = crear_usuario(correo="cajera.t@amerseguros.com", rol=Usuario.Rol.COBROS, sede=tunja)
    pagar(cajera, mensual, "10000")
    assert caja.caja(cobrador)["recibos"] == []
    assert len(caja.caja(cobrador, tunja.pk)["recibos"]) == 1
    with pytest.raises(ValidationError):
        caja.caja(cobrador, 9999)
    sin_sede = crear_usuario(correo="s@amerseguros.com", rol=Usuario.Rol.COBROS, sede=None)
    assert caja.caja(sin_sede)["sede"] == "Duitama"
    assert not CuadreCaja.objects.exists()


def test_hu034_caja_sin_sedes(crear_usuario):
    sin_sede = crear_usuario(correo="s@amerseguros.com", rol=Usuario.Rol.COBROS, sede=None)
    Sede.objects.all().delete()
    with pytest.raises(ReglaDeNegocio):
        caja.caja(sin_sede)


# --- listado (D9) ---------------------------------------------------------------------------


def test_hu034_listado_busca_y_filtra(cobrador, admin, mensual, crear_poliza):
    a = pagar(cobrador, mensual, "10000", medio="efectivo").recibo
    b = pagar(cobrador, mensual, "20000").recibo
    recibos.anular(admin, b.pk, "Recibo emitido por error")

    def listar(**filtros):
        pagina = filtros.pop("pagina", 1)
        return recibos.listar(cobrador, recibos.Filtros(**filtros), pagina)

    todos = listar()
    assert [r["numero"] for r in todos["resultados"]] == [b.numero, a.numero]
    assert todos["conteos"] == {"todos": 2, "emitido": 1, "anulado": 1}
    assert todos["resultados"][1]["polizas"] == ["REC-1"]
    assert [r["numero"] for r in listar(q=a.numero)["resultados"]] == [a.numero]
    assert listar(q="andina")["total"] == 2
    assert listar(q="900123")["total"] == 2
    assert listar(q="rec-1")["total"] == 2
    assert listar(q="no existe")["total"] == 0
    assert [r["numero"] for r in listar(estado="anulado")["resultados"]] == [b.numero]
    assert listar(sede=a.sede_id, desde=HOY, hasta=HOY)["total"] == 2
    assert listar(desde=HOY + timedelta(days=1))["total"] == 0
    assert listar(hasta=HOY - timedelta(days=1))["total"] == 0
    assert listar(pagina=9)["pagina"] == 1
    # HU-047: varios estados y sedes, o «todas menos».
    assert listar(estado=["emitido", "anulado"])["total"] == 2
    assert listar(sede=[a.sede_id, a.sede_id + 999])["total"] == 2
    assert listar(sede_excluir=[a.sede_id])["total"] == 0


# --- API ------------------------------------------------------------------------------------


def test_hu034_endpoints(cliente_de, cobrador, admin, usuario_asesor, mensual):
    pago = pagar(cobrador, mensual, "150000", medio="efectivo")
    cobros_api, admin_api, asesor_api = (
        cliente_de(cobrador),
        cliente_de(admin),
        cliente_de(usuario_asesor),
    )

    cartera = cobros_api.get(f"/api/polizas/{mensual.pk}/cobros").json()
    assert cartera["pagos"][0]["recibo_numero"] == pago.recibo.numero
    assert cartera["pagos"][0]["anulado"] is False

    lista = asesor_api.get("/api/cobros/recibos?q=REC-1")
    assert lista.status_code == 200 and lista.json()["total"] == 1
    varios = asesor_api.get("/api/cobros/recibos?estado=emitido,anulado&sede_excluir=99999")
    assert varios.status_code == 200 and varios.json()["total"] == 1
    assert asesor_api.get("/api/cobros/recibos?estado=raro").status_code == 422
    detalle = asesor_api.get(f"/api/cobros/recibos/{pago.recibo_id}")
    assert detalle.status_code == 200 and detalle.json()["pagos"][0]["poliza_numero"] == "REC-1"
    assert asesor_api.get("/api/cobros/recibos/99999").status_code == 404
    assert asesor_api.get("/api/cobros/caja").status_code == 403
    assert asesor_api.get("/api/cobros/cuadres").status_code == 403

    abierta = cobros_api.get("/api/cobros/caja")
    assert abierta.status_code == 200 and abierta.json()["efectivo_esperado"] == "150000.00"
    anular = f"/api/cobros/recibos/{pago.recibo_id}/anular"
    assert asesor_api.post(anular, json.dumps({"motivo": "Recibo con error"})).status_code == 403
    assert admin_api.post(anular, json.dumps({"motivo": "x"})).status_code == 422

    cerrada = cobros_api.post("/api/cobros/caja/cerrar", json.dumps({"efectivo_contado": "150000"}))
    assert cerrada.status_code == 201, cerrada.content
    cuadre = cerrada.json()
    assert cuadre["estado"] == "Cerrado" and cuadre["diferencia"] == "0.00"
    assert len(cuadre["recibos"]) == 1
    otra = cobros_api.post("/api/cobros/caja/cerrar", json.dumps({"efectivo_contado": "0"}))
    assert otra.status_code == 409
    assert cobros_api.get("/api/cobros/cuadres").json()["total"] == 1
    assert cobros_api.get(f"/api/cobros/cuadres/{cuadre['id']}").status_code == 200

    anulado = admin_api.post(anular, json.dumps({"motivo": "Recibo emitido a otro cliente"}))
    assert anulado.status_code == 200, anulado.content
    assert anulado.json()["estado"] == "anulado" and anulado.json()["puede_anular"] is False
    assert admin_api.post(anular, json.dumps({"motivo": "Otra vez lo mismo"})).status_code == 409
    pagos = admin_api.get(f"/api/polizas/{mensual.pk}/cobros").json()["pagos"]
    reverso = next(p for p in pagos if p["reversa_de_id"] == pago.pk)
    assert reverso["valor"] == "-150000.00" and reverso["recibo_numero"] == pago.recibo.numero
    assert reverso["recibo_id"] == pago.recibo_id
    assert next(p for p in pagos if p["id"] == pago.pk)["anulado"] is True
    pendientes = cobros_api.get("/api/cobros/caja").json()["anulaciones"]
    assert [a["numero"] for a in pendientes] == [pago.recibo.numero]


def test_hu034_textos_y_cuadres_por_sede(cobrador, mensual):
    recibo = pagar(cobrador, mensual, "10000").recibo
    cuadre = caja.cerrar(cobrador, {"efectivo_contado": D("0")})
    assert str(recibo) == recibo.numero
    assert str(cuadre) == "Cuadre Duitama 15/06/2026"
    assert caja.listar_cuadres(cobrador, recibo.sede_id)["total"] == 1
    assert caja.listar_cuadres(cobrador, recibo.sede_id + 100)["total"] == 0
    with pytest.raises(ValidationError) as error:
        PagoCobro(poliza=mensual, valor=None, fecha=HOY).full_clean()
    assert "valor" in error.value.message_dict
