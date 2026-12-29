"""Edición de una póliza emitida (HU-056, design D1–D8).

- `datos_para_editar(usuario, poliza_id)`: `GET /api/polizas/{id}/edicion`, los valores editables
  (con la prima **inicial**, HU-054 D1), las opciones de la pantalla y los bloqueos (D1, D6).
- `editar(usuario, poliza_id, cambios)`: `PATCH /api/polizas/{id}`. Sólo cambia lo enviado y con
  las validaciones de la emisión (D2); re-liquida la prima inicial y le suma los anexos (D3);
  regenera las cuotas sin abonos (D4); el vendedor nuevo arrastra sede, cuenta dueña y comisión
  (D5); deja el evento con los cambios «antes → después» (D8).

Los pagos, las aplicaciones, los recibos, los giros y las comisiones cobradas nunca se tocan.
"""

from datetime import date
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q

from apps.catalogos.models import Aseguradora, ComisionRamo, Ramo
from apps.clientes.models import Cliente
from apps.clientes.services import marcar_cliente_por_poliza_vigente
from apps.comisiones import services as comisiones
from apps.comisiones import vendedores
from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.core.services import registrar_evento
from apps.usuarios.permisos import puede

from . import anexos, cuotas, emision, liquidacion, plan_pago, services
from .models import MONTOS_ANEXO, Poliza, RiesgoPoliza

# --- campos ----------------------------------------------------------------------------------

DATOS = (
    "numero",
    "cliente_id",
    "asegurado_id",
    "relacion_asegurado",
    "aseguradora_id",
    "ramo_id",
    "tipo_colectivo",
    "numero_asegurados",
    "criterio_agrupacion",
    "polizas_a_agrupar",
    "riesgo",
    "renovable",
    "beneficiario_oneroso_nombre",
    "beneficiario_oneroso_documento",
    "beneficiario_en_remision",
    "vendedor_id",
    "observaciones",
    "fecha_expedicion",
)
VIGENCIA = ("fecha_inicio", "fecha_fin")
DINERO = ("prima_neta", "gastos_expedicion", "pct_iva", "pct_comision", "valor_asegurado")
# HU-059: el plan de pago acordado, junto a la periodicidad.
PLAN = ("forma_pago", "numero_cuotas", "dia_pago")
EDITABLES = (*DATOS, *VIGENCIA, "periodicidad", *PLAN, *DINERO)
# D6: en una Cancelada sólo se corrigen datos.
NO_EN_CANCELADA = (*DINERO, *VIGENCIA, "periodicidad", *PLAN, "aseguradora_id", "ramo_id")
TEXTOS = (
    "numero",
    "riesgo",
    "tipo_colectivo",
    "criterio_agrupacion",
    "beneficiario_oneroso_nombre",
    "beneficiario_oneroso_documento",
    "observaciones",
)

ETIQUETAS = {
    "numero": "número",
    "cliente": "tomador",
    "asegurado": "asegurado",
    "relacion_asegurado": "relación",
    "aseguradora": "aseguradora",
    "ramo": "ramo",
    "tipo_colectivo": "tipo de colectivo",
    "numero_asegurados": "número de asegurados",
    "criterio_agrupacion": "criterio de agrupación",
    "polizas_a_agrupar": "pólizas a agrupar",
    "riesgo": "riesgo",
    "renovable": "renovable",
    "beneficiario_oneroso_nombre": "beneficiario oneroso",
    "beneficiario_oneroso_documento": "documento del beneficiario",
    "beneficiario_en_remision": "beneficiario en la remisión",
    "vendedor": "vendedor",
    "sede": "sede",
    "asesor": "cuenta dueña",
    "observaciones": "observaciones",
    "fecha_expedicion": "fecha de expedición",
    "fecha_inicio": "inicio de vigencia",
    "fecha_fin": "fin de vigencia",
    "periodicidad": "periodicidad",
    "forma_pago": "forma de pago",
    "numero_cuotas": "número de cuotas",
    "dia_pago": "día de pago",
    "prima_neta": "prima neta",
    "gastos_expedicion": "gastos de expedición",
    "pct_iva": "% IVA",
    "valor_iva": "IVA",
    "prima_total": "prima anual",
    "total_pagar": "total a pagar",
    "valor_asegurado": "valor asegurado",
}
# D8: el % y los valores de comisión quedan en la bitácora, pero el historial (que ve todo el que
# ve la póliza) no los muestra (HU-020 RN-2).
CAMPOS_COMISION = (
    "pct_comision",
    "valor_comision",
    "comision_neta",
    "vendedor_valor_comision",
    "vendedor_total_pagar",
)
DERIVADOS_VISIBLES = ("valor_iva", "prima_total", "total_pagar")

MENSAJE_ASEGURADO = "El asegurado debe existir y estar activo"
MENSAJE_ASEGURADOS_RIESGOS = (
    "La póliza tiene riesgos: el número de asegurados es el de sus riesgos activos"
)
MENSAJE_CANCELADA = (
    "La póliza está cancelada: sólo se corrigen sus datos; los valores, las fechas, la "
    "periodicidad, la aseguradora y el ramo no cambian. Reactívala primero."
)
MENSAJE_RENOVADA = (
    "La póliza ya fue renovada: su vigencia no cambia porque la renovación empieza donde "
    "termina ésta."
)
MENSAJE_MOVIMIENTOS = (
    "Ya hay giros o comisiones registrados con {aseguradora} para esta póliza: no se puede "
    "cambiar la aseguradora. Anula esos movimientos primero."
)
MENSAJE_ANEXOS_FUERA = (
    "{n} de la póliza quedaría por fuera de la vigencia nueva ({inicio} a {fin}): ajusta las "
    "fechas para que incluyan el inicio de cada anexo."
)
MENSAJE_RIESGOS_FUERA = (
    "{n} de la póliza quedaría por fuera de la vigencia nueva ({inicio} a {fin}): ajusta las "
    "fechas para que incluyan el ingreso y el retiro de cada riesgo."
)

CERO = Decimal("0")


# --- lectura -------------------------------------------------------------------------------


def _iniciales(poliza: Poliza) -> dict:
    """D3: la prima neta de la emisión (sin anexos)."""
    return anexos.valores_iniciales(poliza)


def valores(poliza: Poliza, ve_comision: bool = True) -> dict:
    """Los valores editables actuales (la prima neta, la inicial)."""
    return {
        "tipo": poliza.tipo,
        "numero": poliza.numero,
        "cliente_id": poliza.cliente_id,
        "asegurado_id": poliza.asegurado_id,
        "relacion_asegurado": poliza.relacion_asegurado,
        "aseguradora_id": poliza.aseguradora_id,
        "ramo_id": poliza.ramo_id,
        "tipo_colectivo": poliza.tipo_colectivo,
        "numero_asegurados": poliza.numero_asegurados,
        "criterio_agrupacion": poliza.criterio_agrupacion,
        "polizas_a_agrupar": poliza.polizas_a_agrupar,
        "riesgo": poliza.riesgo,
        "renovable": poliza.renovable,
        "beneficiario_oneroso_nombre": poliza.beneficiario_oneroso_nombre,
        "beneficiario_oneroso_documento": poliza.beneficiario_oneroso_documento,
        "beneficiario_en_remision": poliza.beneficiario_en_remision,
        "vendedor_id": poliza.vendedor_id,
        "observaciones": poliza.observaciones,
        "fecha_expedicion": poliza.fecha_expedicion,
        "fecha_inicio": poliza.fecha_inicio,
        "fecha_fin": poliza.fecha_fin,
        "periodicidad": poliza.periodicidad or None,
        "forma_pago": poliza.forma_pago,
        "numero_cuotas": poliza.numero_cuotas,
        "dia_pago": poliza.dia_pago,
        "prima_neta": _iniciales(poliza)["prima_neta"],
        "gastos_expedicion": poliza.gastos_expedicion,
        "pct_iva": poliza.pct_iva,
        "pct_comision": poliza.pct_comision if ve_comision else None,
        "valor_asegurado": poliza.valor_asegurado,
    }


def _hay_movimientos_con_aseguradora(poliza: Poliza) -> bool:
    """D6: giros (HU-035) o comisiones cobradas (HU-036) vigentes sobre la póliza."""
    from apps.cobros.models import AplicacionComision, DetalleGiro, GiroAseguradora

    registrado = GiroAseguradora.Estado.REGISTRADO
    giros = DetalleGiro.objects.filter(
        aplicacion__cuota__poliza=poliza, giro__estado=registrado
    ).exists()
    return (
        giros
        or AplicacionComision.objects.filter(cuota__poliza=poliza, pago__estado=registrado).exists()
    )


def _tiene_riesgos(poliza: Poliza) -> bool:
    return poliza.tipo == Poliza.Tipo.COLECTIVA and poliza.riesgos.exists()


def bloqueos(poliza: Poliza) -> dict:
    """D6: por grupo de campos, el motivo por el que no se puede cambiar (vacío si se puede)."""
    cancelada = poliza.estado == Poliza.Estado.CANCELADA
    renovada = poliza.estado == Poliza.Estado.RENOVADA
    aseguradora = ""
    if cancelada:
        aseguradora = MENSAJE_CANCELADA
    elif _hay_movimientos_con_aseguradora(poliza):
        aseguradora = MENSAJE_MOVIMIENTOS.format(aseguradora=poliza.aseguradora.nombre)
    return {
        "dinero": MENSAJE_CANCELADA if cancelada else "",
        "vigencia": MENSAJE_CANCELADA if cancelada else (MENSAJE_RENOVADA if renovada else ""),
        "periodicidad": MENSAJE_CANCELADA if cancelada else "",
        "aseguradora": aseguradora,
        "ramo": MENSAJE_CANCELADA if cancelada else "",
        "asegurados": MENSAJE_ASEGURADOS_RIESGOS if _tiene_riesgos(poliza) else "",
    }


def _opciones(usuario, poliza: Poliza) -> dict:
    """D1: lo que la pantalla ofrece; los actuales aunque estén inactivos."""
    aseguradoras = Aseguradora.objects.filter(Q(activa=True) | Q(pk=poliza.aseguradora_id))
    ramos = list(
        Ramo.objects.filter(Q(activo=True) | Q(pk=poliza.ramo_id))
        .select_related("ramo_principal")
        .order_by("ramo_principal__nombre", "subramo")
    )
    por_ramo: dict[int, list[int]] = {}
    for ramo_id, aseguradora_id in ComisionRamo.objects.filter(
        ramo__in=[r.pk for r in ramos]
    ).values_list("ramo_id", "aseguradora_id"):
        por_ramo.setdefault(ramo_id, []).append(aseguradora_id)
    asignables = list(vendedores.asignables(usuario))
    if poliza.vendedor_id and all(v.pk != poliza.vendedor_id for v in asignables):
        asignables.insert(0, poliza.vendedor)
    return {
        "aseguradoras": [
            {"id": a.pk, "nombre": a.nombre, "activa": a.activa}
            for a in aseguradoras.order_by("nombre")
        ],
        "ramos": [
            {
                "id": r.pk,
                "nombre": services.nombre_ramo(r),
                "activo": r.activo,
                "aseguradoras": sorted(por_ramo.get(r.pk, [])),
                "admite_beneficiario": r.ramo_principal.admite_beneficiario_oneroso,
            }
            for r in ramos
        ],
        "vendedores": [
            {
                "id": v.pk,
                "nombre": v.nombre,
                "sede": v.sede.nombre if v.sede_id else None,
                "activo": v.activo,
            }
            for v in asignables
        ],
        "relaciones": list(Poliza.Relacion.values),
    }


def _parte(cliente) -> dict | None:
    if cliente is None:
        return None
    return {"id": cliente.pk, "nombre": cliente.nombre, "documento": cliente.documento}


def datos_para_editar(usuario, poliza_id: int, request=None) -> dict:
    """`GET /api/polizas/{id}/edicion` (D1): 403 si no puede editar esta póliza."""
    poliza = services.obtener_poliza(usuario, poliza_id)
    services.exigir_edicion(usuario, poliza, request)
    ve_comision = puede(usuario, "comisiones.ver")
    totales = anexos.totales_de_anexos(poliza)
    con_prima = poliza.anexos.exclude(prima_neta__isnull=True).exclude(prima_neta=0)
    return {
        "poliza_id": poliza.pk,
        "estado": poliza.estado,
        "valores": valores(poliza, ve_comision),
        "cliente": _parte(poliza.cliente),
        "asegurado": _parte(poliza.asegurado),
        "vendedor": poliza.vendedor.nombre if poliza.vendedor_id else None,
        "anexos": {
            "cantidad": con_prima.count(),
            "prima_neta": totales["prima_neta"],
        },
        "riesgos_activos": poliza.riesgos.filter(estado=RiesgoPoliza.Estado.ACTIVO).count(),
        "ve_comision": ve_comision,
        "opciones": _opciones(usuario, poliza),
        "bloqueos": bloqueos(poliza),
    }


# --- edición -------------------------------------------------------------------------------


def _normalizar(campo: str, valor):
    if campo in TEXTOS:
        valor = valor or ""
        return valor.strip() if campo == "observaciones" else " ".join(valor.split())
    if campo in DINERO and valor is not None:
        return Decimal(valor)
    return valor


def _cambios_reales(cambios: dict, actual: dict, ve_comision: bool) -> dict:
    """Los campos enviados que de verdad cambian (el % de comisión sólo con `comisiones.ver`)."""
    reales = {}
    for campo, valor in cambios.items():
        if campo not in EDITABLES or (campo == "pct_comision" and not ve_comision):
            continue
        valor = _normalizar(campo, valor)
        if valor != _normalizar(campo, actual[campo]):
            reales[campo] = valor
    return reales


def _fecha(valor: date) -> str:
    return valor.strftime("%d/%m/%Y")


def _exigir_bloqueos(poliza: Poliza, cambios: dict, datos: dict) -> None:
    """D6: 409 sin cambiar nada."""
    if poliza.estado == Poliza.Estado.CANCELADA:
        campo = next((c for c in NO_EN_CANCELADA if c in cambios), None)
        if campo is not None:
            raise ReglaDeNegocio("poliza_cancelada", MENSAJE_CANCELADA, campo)
    vigencia = [c for c in VIGENCIA if c in cambios]
    if vigencia and poliza.estado == Poliza.Estado.RENOVADA:
        raise ReglaDeNegocio("poliza_renovada", MENSAJE_RENOVADA, vigencia[0])
    if "aseguradora_id" in cambios and _hay_movimientos_con_aseguradora(poliza):
        raise ReglaDeNegocio(
            "aseguradora_con_movimientos",
            MENSAJE_MOVIMIENTOS.format(aseguradora=poliza.aseguradora.nombre),
            "aseguradora_id",
        )
    if "numero_asegurados" in cambios and _tiene_riesgos(poliza):
        raise ValidationError({"numero_asegurados": MENSAJE_ASEGURADOS_RIESGOS})
    inicio, fin = datos["fecha_inicio"], datos["fecha_fin"]
    if not vigencia or not inicio or not fin or fin <= inicio:
        return  # sin cambio de vigencia, o la validación de fechas responde 422
    textos = {"inicio": _fecha(inicio), "fin": _fecha(fin)}
    fuera = poliza.anexos.filter(Q(fecha_inicio__lt=inicio) | Q(fecha_inicio__gt=fin)).count()
    if fuera:
        n = "1 anexo" if fuera == 1 else f"{fuera} anexos"
        raise ReglaDeNegocio(
            "fechas_fuera_de_anexos", MENSAJE_ANEXOS_FUERA.format(n=n, **textos), vigencia[0]
        )
    fuera = poliza.riesgos.filter(
        Q(fecha_ingreso__lt=inicio)
        | Q(fecha_ingreso__gt=fin)
        | Q(fecha_retiro__lt=inicio)
        | Q(fecha_retiro__gt=fin)
    ).count()
    if fuera:
        n = "1 riesgo" if fuera == 1 else f"{fuera} riesgos"
        raise ReglaDeNegocio(
            "fechas_fuera_de_riesgos", MENSAJE_RIESGOS_FUERA.format(n=n, **textos), vigencia[0]
        )


def _referencias(usuario, poliza: Poliza, cambios: dict, datos: dict) -> dict:
    """D2: valida sólo las referencias que cambian (las actuales pueden estar inactivas)."""
    errores, nuevas = {}, {}
    activos = Cliente.objects.filter(es_borrador=False).exclude(estado=Cliente.Estado.INACTIVO)
    if "cliente_id" in cambios:
        nuevas["cliente"] = activos.filter(pk=datos["cliente_id"]).first()
        if nuevas["cliente"] is None:
            errores["cliente_id"] = emision.MENSAJE_CLIENTE
    if "asegurado_id" in cambios and datos["asegurado_id"] is not None:
        nuevas["asegurado"] = activos.filter(pk=datos["asegurado_id"]).first()
        if nuevas["asegurado"] is None:
            errores["asegurado_id"] = MENSAJE_ASEGURADO
    if "aseguradora_id" in cambios:
        nuevas["aseguradora"] = Aseguradora.objects.filter(
            pk=datos["aseguradora_id"], activa=True
        ).first()
        if nuevas["aseguradora"] is None:
            errores["aseguradora_id"] = emision.MENSAJE_ASEGURADORA
    if "ramo_id" in cambios:
        nuevas["ramo"] = (
            Ramo.objects.select_related("ramo_principal")
            .filter(pk=datos["ramo_id"], activo=True)
            .first()
        )
        if nuevas["ramo"] is None:
            errores["ramo_id"] = emision.MENSAJE_RAMO
    if (
        ("aseguradora_id" in cambios or "ramo_id" in cambios)
        and "aseguradora_id" not in errores
        and "ramo_id" not in errores
        and datos["ramo_id"]
        and datos["aseguradora_id"]
        and not ComisionRamo.objects.filter(
            ramo_id=datos["ramo_id"], aseguradora_id=datos["aseguradora_id"]
        ).exists()
    ):
        errores["ramo_id"] = emision.MENSAJE_RAMO_SIN_ASEGURADORA
    if "vendedor_id" in cambios:
        vendedor_id = datos["vendedor_id"]
        nuevas["vendedor"] = (
            vendedores.asignables(usuario).filter(pk=vendedor_id).first() if vendedor_id else None
        )
        if nuevas["vendedor"] is None:
            errores["vendedor_id"] = emision.MENSAJE_VENDEDOR
    if errores:
        raise ValidationError(errores)
    return nuevas


def _liquidar(usuario, poliza: Poliza, datos: dict, cambios: dict):
    """D3: la prima inicial liquidada (con los % congelados si no cambian aseguradora ni ramo)."""
    ramo, aseguradora = poliza.ramo, poliza.aseguradora
    try:
        if "aseguradora_id" in cambios or "ramo_id" in cambios:
            ve_comision = puede(usuario, "comisiones.ver")
            return liquidacion.liquidar_para(
                ramo,
                aseguradora,
                datos["prima_neta"],
                gastos_expedicion=cambios.get("gastos_expedicion"),
                pct_iva=cambios.get("pct_iva"),
                pct_comision=cambios.get("pct_comision") if ve_comision else None,
                valor_asegurado=datos["valor_asegurado"],
            )
        return liquidacion.liquidar(
            liquidacion.Entrada(
                prima=datos["prima_neta"],
                modo="neta",
                pct_iva=datos["pct_iva"],
                aplica_iva=ramo.aplica_iva,
                gastos_expedicion=datos["gastos_expedicion"],
                calcular_iva_gastos=ramo.calcular_iva_gastos,
                pct_comision=poliza.pct_comision
                if datos["pct_comision"] is None
                else datos["pct_comision"],
                pct_retencion=poliza.pct_retencion,
                pct_retencion_iva=poliza.pct_retencion_iva,
                pct_retencion_ica=poliza.pct_retencion_ica,
                valor_asegurado=datos["valor_asegurado"],
                pct_iva_comision=aseguradora.pct_iva,
                agencia_responsable_iva=settings.AGENCIA_RESPONSABLE_IVA,
            )
        )
    except ValidationError as error:
        errores = error.message_dict
        if "prima" in errores:
            errores["prima_neta"] = errores.pop("prima")
        raise ValidationError(errores) from error


def _texto(valor):
    """Valor para la bitácora: referencias por nombre, booleanos en texto, fechas en ISO."""
    if valor is None:
        return None
    if isinstance(valor, bool):
        return "Sí" if valor else "No"
    if isinstance(valor, date):
        return valor.isoformat()
    if hasattr(valor, "nombre"):
        return valor.nombre
    if isinstance(valor, Ramo):
        return services.nombre_ramo(valor)
    return valor


def _foto(poliza: Poliza) -> dict:
    """Lo que el historial compara antes y después (D8)."""
    foto = {campo: getattr(poliza, campo) for campo in (*DATOS, *VIGENCIA, "periodicidad", *PLAN)}
    for campo in ("cliente", "asegurado", "aseguradora", "vendedor", "sede", "asesor"):
        foto.pop(f"{campo}_id", None)
        foto[campo] = getattr(poliza, campo)
    foto["ramo"] = services.nombre_ramo(poliza.ramo)
    foto.pop("ramo_id", None)
    for campo in ("prima_neta", "gastos_expedicion", "pct_iva", "valor_asegurado"):
        foto[campo] = getattr(poliza, campo)
    for campo in (*DERIVADOS_VISIBLES, *CAMPOS_COMISION):
        foto[campo] = getattr(poliza, campo)
    return {campo: _texto(valor) for campo, valor in foto.items()}


def _validar_modelo(poliza: Poliza, tocados: set[str]) -> None:
    """D2: `full_clean`, pero sólo los errores de lo que se tocó (una póliza importada con datos
    incompletos admite corregir otros campos)."""
    try:
        poliza.full_clean(validate_constraints=False)
    except ValidationError as error:
        relevantes = {c: m for c, m in error.message_dict.items() if c in tocados}
        if relevantes:
            raise ValidationError(relevantes) from error


def _tocados(cambios: dict, dinero: bool) -> set[str]:
    tocados = set(cambios)
    for grupo in (("fecha_inicio", "fecha_fin", "fecha_expedicion"), DINERO):
        if tocados & set(grupo):
            tocados |= set(grupo)
    if dinero:
        tocados |= {*DINERO, *MONTOS_ANEXO}
    tocados |= {c.removesuffix("_id") for c in cambios if c.endswith("_id")}
    return tocados


@transaction.atomic
def editar(usuario, poliza_id: int, cambios: dict, request=None) -> Poliza:
    """`PATCH /api/polizas/{id}` (D1–D8). Sin cambios reales no escribe nada."""
    poliza = services.obtener_poliza(usuario, poliza_id)
    services.exigir_edicion(usuario, poliza, request)
    poliza = (
        Poliza.objects.select_for_update()
        .select_related(
            "cliente", "asegurado", "aseguradora", "ramo__ramo_principal", "vendedor", "sede"
        )
        .get(pk=poliza.pk)
    )
    ve_comision = puede(usuario, "comisiones.ver")
    actual = valores(poliza)
    cambios = _cambios_reales(cambios, actual, ve_comision)
    if not cambios:
        return poliza
    datos = {**actual, **cambios}

    # D2: obligatorios de la emisión, sólo de lo que se cambió.
    faltantes = {c: m for c, m in emision.campos_faltantes(datos).items() if c in cambios}
    if faltantes:
        raise ValidationError(faltantes)
    _exigir_bloqueos(poliza, cambios, datos)
    nuevas = _referencias(usuario, poliza, cambios, datos)
    if "numero" in cambios or "aseguradora_id" in cambios:
        existente = (
            emision.polizas_con_numero(datos["numero"])
            .filter(aseguradora_id=datos["aseguradora_id"])
            .exclude(pk=poliza.pk)
            .first()
        )
        if existente is not None:
            raise ReglaDeNegocio(
                "numero_duplicado", emision.mensaje_numero_existente(existente), "numero"
            )

    antes = _foto(poliza)
    cliente_nuevo = "cliente_id" in cambios
    _aplicar(poliza, cambios, nuevas, usuario)
    dinero = bool(set(cambios) & {*DINERO, "aseguradora_id", "ramo_id"})
    if dinero:
        totales = anexos.totales_de_anexos(poliza)
        campos = _liquidar(usuario, poliza, datos, cambios).campos_poliza()
        for campo in MONTOS_ANEXO:
            campos[campo] = campos[campo] + totales[campo]
        for campo, valor in campos.items():
            setattr(poliza, campo, valor)
    # D5: el vendedor nuevo con su esquema; el mismo, con sus % congelados.
    if "vendedor_id" in cambios:
        comisiones.congelar(poliza)
    elif dinero and poliza.vendedor_id:
        comisiones.recalcular_congelada(poliza)
    vigencia = bool(set(cambios) & {*VIGENCIA, "periodicidad"})
    if vigencia and poliza.periodicidad and "forma_pago" not in cambios:
        poliza.forma_pago = cuotas.forma_para(
            poliza.periodicidad, poliza.fecha_inicio, poliza.fecha_fin, poliza.forma_pago
        )
    plan = bool(set(cambios) & {"periodicidad", *PLAN})
    if (plan or vigencia or dinero) and poliza.periodicidad:
        cuotas_cambian = bool(set(cambios) & {"forma_pago", "numero_cuotas"})
        _normalizar_plan(poliza, conservar_valores=not (vigencia or dinero or cuotas_cambian))
    _validar_modelo(poliza, _tocados(cambios, dinero))
    # D5: nadie deja una póliza en un estado que no podría editar.
    services.exigir_edicion(usuario, poliza, request)
    poliza.actualizado_por = usuario
    poliza.save()

    if dinero or vigencia or plan:
        cuotas.asegurar(poliza, usuario)
        cuotas.sincronizar(poliza, usuario)
    if set(cambios) & set(VIGENCIA):
        _recalcular_siniestros(poliza)
    # D7: el tomador nuevo de una póliza en vigor pasa a Cliente (HU-009 RN-2).
    if cliente_nuevo and Poliza.objects.en_vigor(services.hoy()).filter(pk=poliza.pk).exists():
        marcar_cliente_por_poliza_vigente(usuario, poliza.cliente)
    _registrar(usuario, poliza, antes)
    return poliza


def _normalizar_plan(poliza: Poliza, conservar_valores: bool) -> None:
    """HU-059: el plan coherente (Contado → Única). Si cambian las cuotas, la vigencia o el
    total, los valores propios de un Acuerdo de pago se descartan (vuelven a ser iguales)."""
    plan = plan_pago.normalizar(
        {
            "forma_pago": poliza.forma_pago,
            "periodicidad": poliza.periodicidad,
            "numero_cuotas": poliza.numero_cuotas,
            "dia_pago": poliza.dia_pago,
            "valores_cuotas": poliza.valores_cuotas if conservar_valores else [],
        },
        poliza.fecha_inicio,
        poliza.fecha_fin,
        poliza.total_pagar,
    )
    plan_pago.asignar(poliza, plan)


def _aplicar(poliza: Poliza, cambios: dict, nuevas: dict, usuario) -> None:
    """Deja en `poliza` los campos cambiados (sin guardar)."""
    for campo, valor in cambios.items():
        if campo in DINERO:
            continue  # D3: los valores salen de la liquidación
        if campo.endswith("_id"):
            nombre = campo.removesuffix("_id")
            setattr(poliza, nombre, nuevas.get(nombre))
        else:
            setattr(poliza, campo, valor)
    # El asegurado igual al tomador es "el mismo tomador" (HU-013 CA-3).
    if poliza.asegurado_id and poliza.asegurado_id == poliza.cliente_id:
        poliza.asegurado = None
    if poliza.asegurado_id is None and "relacion_asegurado" not in cambios:
        poliza.relacion_asegurado = Poliza.Relacion.MISMA_PERSONA
    # Los campos del tipo que no aplican quedan vacíos, como en la emisión.
    if poliza.tipo != Poliza.Tipo.COLECTIVA:
        poliza.tipo_colectivo, poliza.numero_asegurados = "", None
    if poliza.tipo != Poliza.Tipo.AGRUPADORA:
        poliza.criterio_agrupacion, poliza.polizas_a_agrupar = "", None
    if "vendedor_id" in cambios:
        vendedor = nuevas["vendedor"]
        poliza.sede = vendedor.sede
        poliza.asesor = emision.cuenta_duena(vendedor, usuario)


def _recalcular_siniestros(poliza: Poliza) -> None:
    """D7: la marca «fuera de vigencia» de los siniestros con la vigencia nueva."""
    from .siniestros import fuera_de_vigencia

    for siniestro in poliza.siniestros.all():
        fuera = fuera_de_vigencia(poliza, siniestro.fecha_ocurrencia)
        if fuera != siniestro.fuera_de_vigencia:
            type(siniestro).objects.filter(pk=siniestro.pk).update(fuera_de_vigencia=fuera)


def _registrar(usuario, poliza: Poliza, antes: dict) -> None:
    """D8: un evento `editar` con cada campo «antes → después» (el de comisión, aparte)."""
    despues = _foto(poliza)
    diferencias = {
        campo: {"antes": antes[campo], "despues": despues[campo]}
        for campo in despues
        if antes[campo] != despues[campo]
    }
    visibles = {c: v for c, v in diferencias.items() if c not in CAMPOS_COMISION}
    de_comision = {c: v for c, v in diferencias.items() if c in CAMPOS_COMISION}
    nombres = [ETIQUETAS.get(c, c) for c in visibles if c not in DERIVADOS_VISIBLES]
    resumen = "Editó la póliza" + (f": {', '.join(nombres)}" if nombres else "")
    registrar_evento(
        usuario,
        Bitacora.Accion.EDITAR,
        poliza,
        resumen=resumen,
        datos={"cambios": visibles, "cambios_comision": de_comision},
    )
