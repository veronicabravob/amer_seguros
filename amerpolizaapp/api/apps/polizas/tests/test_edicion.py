"""HU-056: editar una póliza emitida (apps.polizas.edicion, design D1–D8). Datos ficticios."""

import json
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.catalogos.models import ComisionRamo
from apps.clientes.models import Cliente
from apps.core.excepciones import AccesoNegado, ReglaDeNegocio
from apps.core.models import Bitacora
from apps.parametros.models import MotivoPoliza
from apps.polizas import anexos, cobros, cuotas, edicion, emision, historial
from apps.polizas.models import Poliza, RiesgoPoliza
from apps.usuarios import permisos
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal
P = Poliza.Periodicidad


@pytest.fixture
def admin(usuario_admin, crear_vendedor, crear_sede):
    crear_vendedor(usuario=usuario_admin, sede=crear_sede("Duitama"))
    return usuario_admin


@pytest.fixture
def otro_vendedor(crear_vendedor, crear_sede):
    """El vendedor correcto (el reportado por AMER): sin cuenta, de otra sede y con el 20 %."""
    return crear_vendedor("Vendedora Correcta", sede=crear_sede("Tunja"), pct_comision=D("20"))


@pytest.fixture
def config(crear_ramo, crear_aseguradora):
    ramo = crear_ramo()
    aseguradora = crear_aseguradora(pct_iva=D("19"))
    ComisionRamo.objects.create(ramo=ramo, aseguradora=aseguradora, pct=D("15"))
    return ramo, aseguradora


@pytest.fixture
def cobrador(crear_usuario):
    return crear_usuario(
        correo="julian.castro@amerseguros.com", nombre="Julián Castro", rol=Usuario.Rol.COBROS
    )


@pytest.fixture
def emitir(admin, config, crear_cliente_poliza):
    ramo, aseguradora = config

    def _emitir(**extra):
        datos = {
            "tipo": "Individual",
            "numero": "EDI-0056-26",
            "cliente_id": crear_cliente_poliza(nombre="Tomador Ficticio SAS").pk,
            "aseguradora_id": aseguradora.pk,
            "ramo_id": ramo.pk,
            "fecha_expedicion": HOY,  # HU-051: obligatoria
            "fecha_inicio": HOY,
            "fecha_fin": HOY + timedelta(days=365),
            "riesgo": "Placa FIC-056",
            "prima_neta": D("1000000"),
            **extra,
        }
        return emision.crear_poliza(admin, datos)

    return _emitir


def releer(poliza: Poliza) -> Poliza:
    return Poliza.objects.select_related("vendedor", "sede", "asesor").get(pk=poliza.pk)


def eventos_de_edicion(poliza: Poliza):
    return Bitacora.objects.filter(
        entidad="polizas.Poliza", entidad_id=str(poliza.pk), accion=Bitacora.Accion.EDITAR
    )


# --- D1: datos para editar ---------------------------------------------------------------------


def test_hu056_d1_datos_para_editar_con_la_prima_inicial(emitir, admin, cliente_admin):
    poliza = emitir()
    motivo = MotivoPoliza.objects.create(nombre="Inclusión ficticia", anexo=True)
    anexos.registrar(
        admin,
        poliza.pk,
        {
            "motivo_id": motivo.pk,
            "fecha_expedicion": HOY,
            "fecha_inicio": HOY,
            "descripcion": "Incluye un accesorio",
            "prima_neta": D("200000"),
        },
    )
    r = cliente_admin.get(f"/api/polizas/{poliza.pk}/edicion")
    assert r.status_code == 200
    cuerpo = r.json()
    assert D(cuerpo["valores"]["prima_neta"]) == D("1000000")
    assert cuerpo["anexos"]["cantidad"] == 1
    assert D(cuerpo["anexos"]["prima_neta"]) == D("200000")
    assert cuerpo["valores"]["vendedor_id"] == admin.vendedor.pk
    assert [v["id"] for v in cuerpo["opciones"]["vendedores"]] == [admin.vendedor.pk]
    assert cuerpo["opciones"]["ramos"][0]["aseguradoras"] == [poliza.aseguradora_id]
    assert set(cuerpo["bloqueos"].values()) == {""}


# --- CA-3: el vendedor (el caso reportado) -------------------------------------------------------


def test_hu056_ca3_corregir_el_vendedor(emitir, admin, otro_vendedor, cliente_admin):
    poliza = emitir()
    assert poliza.vendedor_pct_comision == D("10")

    r = cliente_admin.patch(
        f"/api/polizas/{poliza.pk}", json.dumps({"vendedor_id": otro_vendedor.pk})
    )

    assert r.status_code == 200, r.content
    assert r.json()["vendedor"] == "Vendedora Correcta"
    poliza = releer(poliza)
    assert poliza.vendedor == otro_vendedor
    assert poliza.sede == otro_vendedor.sede
    # Sin cuenta enlazada, la cuenta dueña es quien edita (como al emitir, HU-017 D1).
    assert poliza.asesor == admin
    assert poliza.vendedor_pct_comision == D("20")
    assert poliza.vendedor_valor_comision == D("200000")
    assert poliza.prima_neta == D("1000000")


def test_hu056_ca3_la_cuenta_duena_sigue_al_vendedor(emitir, admin, crear_vendedor, usuario_asesor):
    poliza = emitir()
    del_asesor = crear_vendedor(usuario=usuario_asesor)
    edicion.editar(admin, poliza.pk, {"vendedor_id": del_asesor.pk})
    poliza = releer(poliza)
    assert poliza.asesor == usuario_asesor
    assert poliza.sede == del_asesor.sede


def test_hu056_ca2_vendedor_inactivo_responde_422(emitir, admin, otro_vendedor):
    poliza = emitir()
    otro_vendedor.activo = False
    otro_vendedor.save()
    with pytest.raises(ValidationError) as error:
        edicion.editar(admin, poliza.pk, {"vendedor_id": otro_vendedor.pk})
    assert list(error.value.message_dict) == ["vendedor_id"]
    assert releer(poliza).vendedor == admin.vendedor


def test_hu056_d2_un_vendedor_actual_inactivo_no_impide_editar_otros_campos(emitir, admin):
    poliza = emitir()
    vendedor = admin.vendedor
    vendedor.activo = False
    vendedor.save()
    edicion.editar(admin, poliza.pk, {"riesgo": "Placa FIC-999"})
    assert releer(poliza).riesgo == "Placa FIC-999"


# --- CA-4: dinero (D3) ---------------------------------------------------------------------------


def test_hu056_ca4_la_prima_se_reliquida_con_los_porcentajes_congelados(emitir, admin, config):
    poliza = emitir()
    _ramo, aseguradora = config
    # La configuración de hoy cambia: la edición no la adopta.
    ComisionRamo.objects.filter(aseguradora=aseguradora).update(pct=D("30"))
    admin.vendedor.pct_comision = D("50")
    admin.vendedor.save()

    edicion.editar(admin, poliza.pk, {"prima_neta": D("1500000")})

    poliza = releer(poliza)
    assert poliza.prima_neta == D("1500000")
    assert poliza.valor_iva == D("285000")
    assert poliza.total_pagar == D("1785000")
    assert poliza.pct_comision == D("15")
    assert poliza.valor_comision == D("225000")
    assert poliza.vendedor_pct_comision == D("10")
    assert poliza.vendedor_valor_comision == D("150000")


def test_hu056_ca4_la_prima_editada_es_la_inicial_y_se_suman_los_anexos(emitir, admin):
    poliza = emitir()
    motivo = MotivoPoliza.objects.create(nombre="Inclusión ficticia", anexo=True)
    anexos.registrar(
        admin,
        poliza.pk,
        {
            "motivo_id": motivo.pk,
            "fecha_expedicion": HOY,
            "fecha_inicio": HOY,
            "descripcion": "Incluye un accesorio",
            "prima_neta": D("200000"),
        },
    )

    edicion.editar(admin, poliza.pk, {"prima_neta": D("1500000")})

    poliza = releer(poliza)
    assert poliza.prima_neta == D("1700000")
    assert poliza.prima_total == D("2023000")
    assert anexos.resumen_valores(poliza)["prima_neta_inicial"] == D("1500000")
    assert anexos.resumen_valores(poliza)["prima_neta_anexos"] == D("200000")
    assert sum(c.valor for c in poliza.cuotas.all()) == poliza.total_pagar


def test_hu056_ca4_con_una_cuota_pagada_no_toca_lo_pagado(emitir, admin, cobrador):
    poliza = emitir(periodicidad="Mensual")
    primera = poliza.cuotas.order_by("numero").first()
    cobros.registrar_pago(cobrador, poliza.pk, {"valor": primera.valor, "fecha": HOY})

    edicion.editar(admin, poliza.pk, {"prima_neta": D("2000000")})

    poliza = releer(poliza)
    plan = list(poliza.cuotas.order_by("numero"))
    assert plan[0].valor == primera.valor
    assert plan[0].valor_pagado == primera.valor
    assert sum(c.valor for c in plan) == poliza.total_pagar == D("2380000")
    assert len(plan) == 12


def test_hu056_ca4_bajar_la_prima_por_debajo_de_lo_pagado_deja_saldo_a_favor(
    emitir, admin, cobrador
):
    poliza = emitir()
    cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("1190000"), "fecha": HOY})
    edicion.editar(admin, poliza.pk, {"prima_neta": D("500000")})
    poliza = releer(poliza)
    assert poliza.total_pagar == D("595000")
    assert [(c.valor, c.valor_pagado) for c in poliza.cuotas.all()] == [
        (D("1190000"), D("1190000"))
    ]
    assert cuotas.saldo(poliza) == 0


def test_hu056_ca2_prima_en_cero_responde_422(emitir, admin, cliente_admin):
    poliza = emitir()
    r = cliente_admin.patch(f"/api/polizas/{poliza.pk}", json.dumps({"prima_neta": "0"}))
    assert r.status_code == 422
    assert r.json()["campo"] == "prima_neta"
    assert releer(poliza).prima_neta == D("1000000")


def test_hu056_d3_el_porcentaje_de_comision_solo_con_comisiones_ver(emitir, admin, monkeypatch):
    poliza = emitir()
    edicion.editar(admin, poliza.pk, {"pct_comision": D("12")})
    assert releer(poliza).valor_comision == D("120000")
    monkeypatch.setitem(permisos.MATRIZ, "comisiones.ver", {})
    edicion.editar(admin, poliza.pk, {"pct_comision": D("40")})
    assert releer(poliza).pct_comision == D("12")


# --- CA-5: fechas y periodicidad (D4) -------------------------------------------------------------


def test_hu056_ca5_acortar_la_vigencia_regenera_las_cuotas(emitir, admin):
    poliza = emitir(periodicidad="Mensual")
    assert poliza.cuotas.count() == 12
    nuevo_fin = HOY + timedelta(days=182)
    edicion.editar(admin, poliza.pk, {"fecha_fin": nuevo_fin})
    poliza = releer(poliza)
    assert poliza.fecha_fin == nuevo_fin
    assert poliza.cuotas.count() == 6
    assert sum(c.valor for c in poliza.cuotas.all()) == poliza.total_pagar


def test_hu056_ca5_cambiar_la_periodicidad(emitir, admin):
    poliza = emitir()
    edicion.editar(admin, poliza.pk, {"periodicidad": "Trimestral"})
    poliza = releer(poliza)
    assert poliza.periodicidad == "Trimestral"
    assert poliza.forma_pago == Poliza.FormaPago.FRACCIONADO
    assert poliza.cuotas.count() == 4


def test_hu056_ca2_fin_antes_del_inicio_responde_422(emitir, admin):
    poliza = emitir()
    with pytest.raises(ValidationError) as error:
        edicion.editar(admin, poliza.pk, {"fecha_fin": HOY - timedelta(days=1)})
    assert "fecha_fin" in error.value.message_dict


def test_hu056_hu051_la_expedicion_es_obligatoria_y_puede_ser_posterior_al_inicio(emitir, admin):
    poliza = emitir()
    with pytest.raises(ValidationError) as error:
        edicion.editar(admin, poliza.pk, {"fecha_expedicion": None})
    assert error.value.message_dict["fecha_expedicion"] == [emision.MENSAJE_EXPEDICION_OBLIGATORIA]
    posterior = poliza.fecha_inicio + timedelta(days=10)
    edicion.editar(admin, poliza.pk, {"fecha_expedicion": posterior})
    assert releer(poliza).fecha_expedicion == posterior


def test_hu056_ca5_vigencia_que_deja_un_anexo_por_fuera(emitir, admin):
    poliza = emitir()
    motivo = MotivoPoliza.objects.create(nombre="Inclusión ficticia", anexo=True)
    anexos.registrar(
        admin,
        poliza.pk,
        {
            "motivo_id": motivo.pk,
            "fecha_expedicion": HOY,
            "fecha_inicio": HOY + timedelta(days=200),
            "descripcion": "Incluye un accesorio",
        },
    )
    with pytest.raises(ReglaDeNegocio) as error:
        edicion.editar(admin, poliza.pk, {"fecha_fin": HOY + timedelta(days=100)})
    assert error.value.codigo == "fechas_fuera_de_anexos"
    assert releer(poliza).fecha_fin == HOY + timedelta(days=365)


def test_hu056_ca5_vigencia_que_deja_un_riesgo_por_fuera(emitir, admin):
    poliza = emitir(
        tipo="Colectiva",
        tipo_colectivo="Empleados",
        riesgo="Empleados ficticios",
        riesgos=[
            {
                "fecha_ingreso": HOY + timedelta(days=150),
                "placa": "FIC056",
                "nombre_asegurado": "Asegurado Ficticio",
                "numero_identificacion": "1000000001",
                "prima_neta": D("1000000"),
            }
        ],
    )
    assert poliza.riesgos.count() == 1
    with pytest.raises(ReglaDeNegocio) as error:
        edicion.editar(admin, poliza.pk, {"fecha_fin": HOY + timedelta(days=100)})
    assert error.value.codigo == "fechas_fuera_de_riesgos"
    with pytest.raises(ValidationError) as invalido:
        edicion.editar(admin, poliza.pk, {"numero_asegurados": 9})
    assert list(invalido.value.message_dict) == ["numero_asegurados"]
    assert edicion.bloqueos(poliza)["asegurados"]
    assert RiesgoPoliza.objects.filter(poliza=poliza).count() == 1


# --- CA-6: bloqueos (D6) -----------------------------------------------------------------------


def test_hu056_ca6_cancelada_solo_corrige_datos(emitir, admin, otro_vendedor, cliente_admin):
    poliza = emitir()
    Poliza.objects.filter(pk=poliza.pk).update(estado=Poliza.Estado.CANCELADA)

    r = cliente_admin.patch(f"/api/polizas/{poliza.pk}", json.dumps({"prima_neta": "2000000"}))
    assert r.status_code == 409
    assert r.json()["codigo"] == "poliza_cancelada"

    edicion.editar(admin, poliza.pk, {"vendedor_id": otro_vendedor.pk})
    assert releer(poliza).vendedor == otro_vendedor
    bloqueos = edicion.bloqueos(releer(poliza))
    assert bloqueos["dinero"] and bloqueos["vigencia"] and bloqueos["aseguradora"]


def test_hu056_ca6_renovada_no_cambia_sus_fechas(emitir, admin):
    poliza = emitir()
    Poliza.objects.filter(pk=poliza.pk).update(estado=Poliza.Estado.RENOVADA)
    with pytest.raises(ReglaDeNegocio) as error:
        edicion.editar(admin, poliza.pk, {"fecha_inicio": HOY + timedelta(days=1)})
    assert error.value.codigo == "poliza_renovada"
    edicion.editar(admin, poliza.pk, {"riesgo": "Placa FIC-001"})
    assert releer(poliza).riesgo == "Placa FIC-001"


@pytest.fixture
def otra_aseguradora(config, crear_aseguradora):
    ramo, _ = config
    otra = crear_aseguradora("Aseguradora Dos", pct_iva=D("19"))
    ComisionRamo.objects.create(ramo=ramo, aseguradora=otra, pct=D("18"))
    return otra


def test_hu056_ca6_cambiar_la_aseguradora_sin_movimientos(emitir, admin, otra_aseguradora):
    poliza = emitir()
    edicion.editar(admin, poliza.pk, {"aseguradora_id": otra_aseguradora.pk})
    poliza = releer(poliza)
    assert poliza.aseguradora == otra_aseguradora
    # D3: con aseguradora nueva se toma la propuesta de su configuración.
    assert poliza.pct_comision == D("18")
    assert poliza.valor_comision == D("180000")


def test_hu056_ca6_aseguradora_con_giros_no_cambia(
    emitir, admin, otra_aseguradora, cobrador, cliente_admin
):
    from apps.cobros.models import DetalleGiro, GiroAseguradora
    from apps.polizas.models import AplicacionPago

    poliza = emitir()
    cobros.registrar_pago(cobrador, poliza.pk, {"valor": D("1190000"), "fecha": HOY})
    giro = GiroAseguradora.objects.create(
        consecutivo=1,
        numero="GA-000001",
        aseguradora=poliza.aseguradora,
        fecha=HOY,
        medio=GiroAseguradora.Medio.TRANSFERENCIA,
        referencia="REF-FICTICIA",
        total_primas=D("1190000"),
        valor=D("1190000"),
    )
    aplicacion = AplicacionPago.objects.get(cuota__poliza=poliza)
    DetalleGiro.objects.create(giro=giro, aplicacion=aplicacion, valor=D("1190000"))

    r = cliente_admin.patch(
        f"/api/polizas/{poliza.pk}", json.dumps({"aseguradora_id": otra_aseguradora.pk})
    )
    assert r.status_code == 409
    assert r.json()["codigo"] == "aseguradora_con_movimientos"
    assert edicion.bloqueos(releer(poliza))["aseguradora"]

    giro.estado = GiroAseguradora.Estado.ANULADO
    giro.save()
    edicion.editar(admin, poliza.pk, {"aseguradora_id": otra_aseguradora.pk})
    assert releer(poliza).aseguradora == otra_aseguradora


def test_hu056_ca2_ramo_no_asociado_a_la_aseguradora_responde_422(emitir, admin, crear_aseguradora):
    poliza = emitir()
    sin_ramo = crear_aseguradora("Aseguradora Sin Ramo")
    with pytest.raises(ValidationError) as error:
        edicion.editar(admin, poliza.pk, {"aseguradora_id": sin_ramo.pk})
    assert list(error.value.message_dict) == ["ramo_id"]


# --- CA-2: número único por aseguradora (HU-044) --------------------------------------------------


def test_hu056_ca2_numero_de_otra_poliza_de_la_misma_aseguradora(
    emitir, admin, cliente_admin, otra_aseguradora
):
    primera = emitir(numero="EDI-0001")
    segunda = emitir(numero="EDI-0002")
    r = cliente_admin.patch(f"/api/polizas/{segunda.pk}", json.dumps({"numero": "edi-0001"}))
    assert r.status_code == 409
    assert r.json()["codigo"] == "numero_duplicado"

    # Cambiar sólo la aseguradora también se verifica contra el número.
    tercera = emitir(numero="EDI-0003", aseguradora_id=otra_aseguradora.pk)
    with pytest.raises(ReglaDeNegocio):
        edicion.editar(
            admin, tercera.pk, {"numero": "EDI-0001", "aseguradora_id": primera.aseguradora_id}
        )

    edicion.editar(admin, tercera.pk, {"numero": "EDI-0001"})
    assert releer(tercera).numero == "EDI-0001"
    # Su propio número no es un duplicado.
    edicion.editar(admin, primera.pk, {"numero": "EDI-0001 ", "riesgo": "Otro"})
    assert releer(primera).numero == "EDI-0001"


# --- partes y otros datos ------------------------------------------------------------------


def test_hu056_tomador_y_asegurado(emitir, admin, crear_cliente_poliza):
    poliza = emitir()
    prospecto = crear_cliente_poliza(nombre="Prospecto Ficticio", estado=Cliente.Estado.PROSPECTO)
    asegurado = crear_cliente_poliza(nombre="Asegurado Ficticio")
    edicion.editar(
        admin,
        poliza.pk,
        {
            "cliente_id": prospecto.pk,
            "asegurado_id": asegurado.pk,
            "relacion_asegurado": "Laboral",
        },
    )
    poliza = Poliza.objects.get(pk=poliza.pk)
    assert poliza.cliente == prospecto
    assert poliza.asegurado == asegurado
    assert poliza.relacion_asegurado == "Laboral"
    prospecto.refresh_from_db()
    assert prospecto.estado == Cliente.Estado.CLIENTE

    edicion.editar(admin, poliza.pk, {"asegurado_id": None})
    poliza = Poliza.objects.get(pk=poliza.pk)
    assert poliza.asegurado is None
    assert poliza.relacion_asegurado == Poliza.Relacion.MISMA_PERSONA


def test_hu056_d2_cliente_inactivo_responde_422(emitir, admin, crear_cliente_poliza):
    poliza = emitir()
    inactivo = crear_cliente_poliza(estado=Cliente.Estado.INACTIVO)
    with pytest.raises(ValidationError) as error:
        edicion.editar(admin, poliza.pk, {"cliente_id": inactivo.pk})
    assert list(error.value.message_dict) == ["cliente_id"]


def test_hu056_d2_poliza_importada_incompleta_admite_corregir_el_vendedor(
    crear_poliza, admin, otro_vendedor, config
):
    ramo, aseguradora = config
    poliza = crear_poliza(ramo=ramo, aseguradora=aseguradora, asesor=admin, riesgo="Placa FIC")
    Poliza.objects.filter(pk=poliza.pk).update(prima_neta=0, total_pagar=0)
    edicion.editar(admin, poliza.pk, {"vendedor_id": otro_vendedor.pk})
    assert releer(poliza).vendedor == otro_vendedor
    with pytest.raises(ValidationError) as error:
        edicion.editar(admin, poliza.pk, {"riesgo": "  "})
    assert list(error.value.message_dict) == ["riesgo"]


# --- CA-7: historial (D8) ----------------------------------------------------------------------


def test_hu056_ca7_el_historial_muestra_cada_cambio(emitir, admin, otro_vendedor, usuario_admin):
    poliza = emitir()
    edicion.editar(admin, poliza.pk, {"vendedor_id": otro_vendedor.pk, "prima_neta": D("1500000")})
    entradas = historial.historial(usuario_admin, poliza.pk)
    entrada = entradas[0]
    assert entrada["tipo"] == "edicion"
    assert entrada["etiqueta"] == "Edición"
    assert entrada["usuario"] == admin.nombre
    assert entrada["resumen"].startswith("Editó la póliza: ")
    cambios = {c["campo"]: (c["antes"], c["despues"]) for c in entrada["cambios"]}
    assert cambios["vendedor"] == (admin.vendedor.nombre, "Vendedora Correcta")
    assert cambios["prima_neta"] == ("1000000.00", "1500000.00")
    assert cambios["total_pagar"] == ("1190000.00", "1785000.00")
    assert "pct_comision" not in cambios and "valor_comision" not in cambios
    evento = eventos_de_edicion(poliza).get()
    assert "valor_comision" in evento.datos["cambios_comision"]


def test_hu056_ca7_sin_cambios_no_escribe_nada(emitir, admin):
    poliza = emitir()
    edicion.editar(
        admin,
        poliza.pk,
        {"numero": poliza.numero, "prima_neta": D("1000000"), "vendedor_id": admin.vendedor.pk},
    )
    assert not eventos_de_edicion(poliza).exists()


# --- CA-8: permisos ----------------------------------------------------------------------------


def test_hu056_ca8_sin_polizas_editar_responde_403(emitir, usuario_asesor, cliente_de):
    """HU-049: el Asesor comercial ya no tiene `polizas.editar`, ni siquiera sobre las suyas."""
    poliza = emitir()
    Poliza.objects.filter(pk=poliza.pk).update(asesor=usuario_asesor)
    cliente = cliente_de(usuario_asesor)
    r = cliente.patch(f"/api/polizas/{poliza.pk}", json.dumps({"riesgo": "Otra cosa"}))
    assert r.status_code == 403
    assert cliente.get(f"/api/polizas/{poliza.pk}/edicion").status_code == 403
    assert releer(poliza).riesgo == "Placa FIC-056"


@pytest.mark.parametrize("rol", [Usuario.Rol.TECNICO, Usuario.Rol.COBROS])
def test_hu056_ca8_tecnico_y_cobros_editan_cualquier_poliza(emitir, crear_usuario, cliente_de, rol):
    """HU-049: Administrador, Cobros y Técnico editan con alcance «todas»."""
    poliza = emitir()
    usuario = crear_usuario(correo="ana.diaz@amerseguros.com", nombre="Ana Díaz", rol=rol)
    cliente = cliente_de(usuario)
    assert cliente.get(f"/api/polizas/{poliza.pk}/edicion").status_code == 200
    r = cliente.patch(f"/api/polizas/{poliza.pk}", json.dumps({"riesgo": "Placa FIC-057"}))
    assert r.status_code == 200, r.content
    assert releer(poliza).riesgo == "Placa FIC-057"


def test_hu056_ca8_alcance_propias(emitir, usuario_asesor, crear_vendedor, monkeypatch):
    """Un perfil con alcance «propias» (hoy ninguno tras HU-049; se simula): sólo las suyas."""
    monkeypatch.setitem(
        permisos.MATRIZ,
        "polizas.editar",
        {permisos.ADMIN: permisos.Alcance.TODAS, permisos.ASESOR: permisos.Alcance.PROPIAS},
    )
    ajena = emitir()
    with pytest.raises(AccesoNegado):
        edicion.editar(usuario_asesor, ajena.pk, {"riesgo": "Otra cosa"})
    with pytest.raises(AccesoNegado):
        edicion.datos_para_editar(usuario_asesor, ajena.pk)

    crear_vendedor(usuario=usuario_asesor)
    Poliza.objects.filter(pk=ajena.pk).update(asesor=usuario_asesor)
    edicion.editar(usuario_asesor, ajena.pk, {"riesgo": "Corregido"})
    assert releer(ajena).riesgo == "Corregido"
