"""HU-060 — Recordatorio de pago al cliente por WhatsApp, con el valor y el link de pago.

- Plantillas (CA-5): tres textos con campos entre llaves. La base guarda sólo los que la agencia
  editó; los demás usan el texto por omisión de este módulo (`POR_OMISION`).
- `armar`: el mensaje de una cuota (recordatorio o riesgo de cancelación, CA-4) o el de todas las
  cuotas por vencer de un cliente (CA-8). Una línea cuyo campo queda vacío se quita: sin link de
  pago (CA-9), sin recibo o sin placa el mensaje no deja «Link: » colgando.
- `registrar_envio`: deja el recordatorio en la cuota y una gestión «Recordatorio enviado» en la
  bitácora de cobro (CA-6). Volver a enviar la misma plantilla de la misma cuota pide confirmación
  (RN-2). Sólo a clientes que autorizaron los avisos de cobro (RN-1).

El envío lo hace la persona: el enlace `https://wa.me/<número>?text=<mensaje>` abre WhatsApp con el
chat del cliente y el texto escrito. Nada sale solo por WhatsApp (eso exige la API de Meta, P-1).
"""

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from urllib.parse import quote

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.clientes.services import puede_notificar
from apps.core.busqueda import normalizar
from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.core.permisos import verificar_permiso
from apps.core.services import guardar, registrar_evento
from apps.notificaciones.plantillas import fecha_larga
from apps.polizas import cuotas as cartera
from apps.polizas import services as polizas
from apps.polizas.models import Cuota, GestionCobro, Poliza, RiesgoPoliza

from .models import PlantillaCobro, RecordatorioCobro

Clave = PlantillaCobro.Clave
CERO = Decimal("0")
PESO = Decimal("1")

# P-2: el listado muestra 10 días; el recordatorio se envía 8 días antes.
DIAS_PROXIMOS = int(getattr(settings, "COBROS_DIAS_PROXIMOS", 10))
DIAS_RECORDATORIO = int(getattr(settings, "COBROS_DIAS_RECORDATORIO", 8))
# P-4: en todas las aseguradoras la póliza se cancela sola 40 días después del día de pago.
DIAS_CANCELACION_AUTOMATICA = 40
LARGO_MAXIMO = 2000

MENSAJE_SIN_LINK = "La aseguradora no tiene link de pago configurado"
MENSAJE_SIN_TELEFONO = "El cliente no tiene teléfono: elige el chat en WhatsApp"
MENSAJE_SIN_AUTORIZACION = "El cliente no autorizó los avisos de cobro"
MENSAJE_YA_ENVIADO = "Ya se envió este recordatorio el {fecha}. ¿Enviarlo otra vez?"
MENSAJE_SIN_CUOTAS = "El cliente no tiene cuotas por vencer en los próximos {dias} días"
MENSAJE_TEXTO_VACIO = "Escribe el texto de la plantilla"
MENSAJE_CAMPO_DESCONOCIDO = "No existe el campo {{{campo}}}. Puedes usar: {campos}"
MENSAJE_CAMPO_DE_OTRA = "El campo {{{campo}}} no se usa en esta plantilla. Puedes usar: {campos}"
MENSAJE_LARGO = f"El texto puede tener hasta {LARGO_MAXIMO} caracteres"

# --- plantillas (CA-5) ----------------------------------------------------------------------

CAMPOS_CUOTA = (
    "cliente", "asesor", "agencia", "poliza", "ramo", "aseguradora", "placa", "cuota", "valor",
    "fecha", "recibo", "link",
)  # fmt: skip
CAMPOS = {
    Clave.RECORDATORIO: CAMPOS_CUOTA,
    Clave.RIESGO_CANCELACION: (*CAMPOS_CUOTA, "fecha_cancelacion"),
    Clave.VARIAS_POLIZAS: ("cliente", "asesor", "agencia", "polizas", "total"),
}

POR_OMISION = {
    Clave.RECORDATORIO: (
        "Hola, {cliente}. Te saluda {asesor} de {agencia}.\n"
        "\n"
        "Te recordamos que la cuota {cuota} de tu póliza {poliza} de {ramo} con {aseguradora} "
        "vence el {fecha}.\n"
        "Vehículo: {placa}\n"
        "Valor a pagar: {valor}\n"
        "N.º de recibo: {recibo}\n"
        "Puedes pagar en este link: {link}\n"
        "\n"
        "Si ya realizaste el pago, por favor ignora este mensaje."
    ),
    Clave.RIESGO_CANCELACION: (
        "Hola, {cliente}. Te saluda {asesor} de {agencia}.\n"
        "\n"
        "La cuota {cuota} de tu póliza {poliza} de {ramo} con {aseguradora} venció el {fecha} y "
        "sigue pendiente de pago.\n"
        "Vehículo: {placa}\n"
        "Valor pendiente: {valor}\n"
        "N.º de recibo: {recibo}\n"
        "Si no se paga antes del {fecha_cancelacion}, la aseguradora cancela la póliza "
        "automáticamente.\n"
        "Puedes pagar en este link: {link}\n"
        "\n"
        "Si ya realizaste el pago, por favor ignora este mensaje."
    ),
    Clave.VARIAS_POLIZAS: (
        "Hola, {cliente}. Te saluda {asesor} de {agencia}.\n"
        "\n"
        "Te recordamos los próximos pagos de tus pólizas:\n"
        "{polizas}\n"
        "\n"
        "Total a pagar: {total}\n"
        "\n"
        "Si ya realizaste el pago, por favor ignora este mensaje."
    ),
}

DESCRIPCION = {
    Clave.RECORDATORIO: f"Cuotas por vencer ({DIAS_RECORDATORIO} días antes)",
    Clave.RIESGO_CANCELACION: (
        f"Cuotas vencidas: la póliza se cancela {DIAS_CANCELACION_AUTOMATICA} días después"
    ),
    Clave.VARIAS_POLIZAS: "Un solo mensaje con todas las cuotas por vencer del cliente",
}

CAMPO = re.compile(r"\{([^{}]*)\}")


def _texto(clave: str) -> tuple[str, bool]:
    guardada = PlantillaCobro.objects.filter(clave=clave).first()
    if guardada is not None:
        return guardada.texto, False
    return POR_OMISION[clave], True


def listar_plantillas() -> list[dict]:
    """`GET /api/cobros/plantillas`."""
    salida = []
    for clave in Clave.values:
        texto, por_omision = _texto(clave)
        salida.append(
            {
                "clave": clave,
                "nombre": Clave(clave).label,
                "descripcion": DESCRIPCION[clave],
                "texto": texto,
                "por_omision": por_omision,
                "campos": list(CAMPOS[clave]),
            }
        )
    return salida


def _clave(clave: str) -> str:
    """Una de las tres plantillas; otra → 404."""
    if clave not in Clave.values:
        raise PlantillaCobro.DoesNotExist(clave)
    return clave


def _validar_texto(clave: str, texto: str) -> str:
    texto = (texto or "").replace("\r\n", "\n").strip()
    if not texto:
        raise ValidationError({"texto": MENSAJE_TEXTO_VACIO})
    if len(texto) > LARGO_MAXIMO:
        raise ValidationError({"texto": MENSAJE_LARGO})
    validos = CAMPOS[clave]
    todos = {c for campos in CAMPOS.values() for c in campos}
    for campo in CAMPO.findall(texto):
        if campo not in validos:
            plantilla = MENSAJE_CAMPO_DE_OTRA if campo in todos else MENSAJE_CAMPO_DESCONOCIDO
            lista = ", ".join(f"{{{c}}}" for c in validos)
            raise ValidationError({"texto": plantilla.format(campo=campo, campos=lista)})
    return texto


@transaction.atomic
def guardar_plantilla(usuario, clave: str, texto: str, request=None) -> dict:
    """`PUT /api/cobros/plantillas/{clave}`: con `cobros.registrar`."""
    verificar_permiso(usuario, "cobros.registrar", request=request)
    clave = _clave(clave)
    texto = _validar_texto(clave, texto)
    plantilla = PlantillaCobro.objects.filter(clave=clave).first() or PlantillaCobro(clave=clave)
    plantilla.texto = texto
    guardar(plantilla, usuario)
    return next(p for p in listar_plantillas() if p["clave"] == clave)


@transaction.atomic
def restaurar_plantilla(usuario, clave: str, request=None) -> dict:
    """`DELETE /api/cobros/plantillas/{clave}`: vuelve al texto por omisión."""
    verificar_permiso(usuario, "cobros.registrar", request=request)
    clave = _clave(clave)
    PlantillaCobro.objects.filter(clave=clave).delete()
    return next(p for p in listar_plantillas() if p["clave"] == clave)


def rellenar(texto: str, valores: dict[str, str]) -> str:
    """Reemplaza los campos; quita la línea de un campo vacío y los renglones en blanco dobles."""
    lineas = []
    for linea in texto.split("\n"):
        campos = CAMPO.findall(linea)
        if campos and any(not valores.get(c) for c in campos):
            continue
        lineas.append(CAMPO.sub(lambda m: valores.get(m.group(1), m.group(0)), linea))
    salida = re.sub(r"\n{3,}", "\n\n", "\n".join(lineas))
    return salida.strip()


# --- datos del mensaje (CA-4) ---------------------------------------------------------------


def pesos(valor: Decimal) -> str:
    return "$ " + f"{Decimal(valor).quantize(PESO, ROUND_HALF_UP):,.0f}".replace(",", ".")


def placas(poliza: Poliza) -> list[str]:
    """Las placas de los vehículos activos; en autos sin riesgos, el riesgo de la póliza.

    Usa `poliza.riesgos.all()` para aprovechar un `prefetch_related("poliza__riesgos")`.
    """
    riesgos = sorted(poliza.riesgos.all(), key=lambda r: r.pk)
    activas = [r.placa for r in riesgos if r.estado == RiesgoPoliza.Estado.ACTIVO and r.placa]
    if activas:
        return activas
    if poliza.riesgo and "auto" in normalizar(poliza.ramo.ramo_principal.nombre):
        return [poliza.riesgo]
    return []


def fecha_cancelacion(cuota: Cuota) -> date:
    return cuota.fecha_vencimiento + timedelta(days=DIAS_CANCELACION_AUTOMATICA)


def plantilla_de(cuota: Cuota, dia: date) -> str:
    """Riesgo de cancelación si la cuota ya venció; si no, recordatorio."""
    return Clave.RIESGO_CANCELACION if cuota.fecha_vencimiento < dia else Clave.RECORDATORIO


def _nombre_de(usuario) -> str:
    return (getattr(usuario, "nombre", "") or "").strip() or settings.AGENCIA_NOMBRE


def _valores_cuota(usuario, cuota: Cuota) -> dict[str, str]:
    poliza = cuota.poliza
    total = Cuota.objects.filter(poliza=poliza).count() or 1
    return {
        "cliente": poliza.cliente.nombre,
        "asesor": _nombre_de(usuario),
        "agencia": settings.AGENCIA_NOMBRE,
        "poliza": poliza.numero,
        "ramo": polizas.nombre_ramo(poliza.ramo),
        "aseguradora": poliza.aseguradora.nombre,
        "placa": ", ".join(placas(poliza)),
        "cuota": f"{cuota.numero} de {total}",
        "valor": pesos(cuota.saldo),
        "fecha": fecha_larga(cuota.fecha_vencimiento),
        "recibo": cuota.numero_recibo_aseguradora,
        "link": (poliza.aseguradora.link_pago or "").strip(),
        "fecha_cancelacion": fecha_larga(fecha_cancelacion(cuota)),
    }


def telefono_whatsapp(telefono: str) -> str:
    """Sólo dígitos y con el indicativo de Colombia si es un celular de 10 dígitos."""
    digitos = re.sub(r"\D", "", telefono or "")
    if len(digitos) == 10 and digitos.startswith("3"):
        return "57" + digitos
    return digitos if len(digitos) >= 10 else ""


def enlace_whatsapp(telefono: str, texto: str) -> str:
    return f"https://wa.me/{telefono}?text={quote(texto, safe='')}"


def _motivo_bloqueo(cliente) -> str | None:
    """RN-1: autorización de datos y preferencia de avisos de cobro (HU-026). El correo no
    importa: el mensaje va por WhatsApp."""
    if puede_notificar(cliente, "notif_cobros_por_vencer"):
        return None
    return MENSAJE_SIN_AUTORIZACION


@dataclass
class Mensaje:
    plantilla: str
    texto: str
    telefono: str
    enlace_whatsapp: str
    avisos: list[str] = field(default_factory=list)
    bloqueo: str | None = None
    enviado_en: object = None
    cuotas: list[int] = field(default_factory=list)


def _ultimo_envio(cuota_ids: list[int], plantilla: str):
    return (
        RecordatorioCobro.objects.filter(cuota_id__in=cuota_ids, plantilla=plantilla)
        .order_by("-creado_en")
        .values_list("creado_en", flat=True)
        .first()
    )


def _cuota_visible(usuario, cuota_id: int) -> Cuota:
    visibles = polizas.polizas_visibles(usuario).exclude(estado=Poliza.Estado.CANCELADA)
    return Cuota.objects.select_related(
        "poliza__cliente", "poliza__aseguradora", "poliza__ramo__ramo_principal"
    ).get(cartera.CON_SALDO, pk=cuota_id, poliza__in=visibles)


def _mensaje(cliente, plantilla: str, texto: str, cuota_ids: list[int], avisos: list[str]):
    telefono = telefono_whatsapp(cliente.telefono)
    if not telefono:
        avisos.append(MENSAJE_SIN_TELEFONO)
    return Mensaje(
        plantilla=plantilla,
        texto=texto,
        telefono=telefono,
        enlace_whatsapp=enlace_whatsapp(telefono, texto),
        avisos=avisos,
        bloqueo=_motivo_bloqueo(cliente),
        enviado_en=_ultimo_envio(cuota_ids, plantilla),
        cuotas=cuota_ids,
    )


def de_cuota(usuario, cuota_id: int, plantilla: str | None = None) -> Mensaje:
    """`GET /api/cobros/cuotas/{id}/recordatorio`: el mensaje de una cuota (CA-4, CA-5)."""
    cuota = _cuota_visible(usuario, cuota_id)
    plantilla = plantilla or plantilla_de(cuota, polizas.hoy())
    valores = _valores_cuota(usuario, cuota)
    avisos = [] if valores["link"] else [MENSAJE_SIN_LINK]
    texto = rellenar(_texto(plantilla)[0], valores)
    return _mensaje(cuota.poliza.cliente, plantilla, texto, [cuota.pk], avisos)


def _cuotas_del_cliente(usuario, cliente_id: int, dia: date, dias: int):
    visibles = polizas.polizas_visibles(usuario).exclude(estado=Poliza.Estado.CANCELADA)
    return list(
        Cuota.objects.filter(
            cartera.CON_SALDO,
            poliza__in=visibles,
            poliza__cliente_id=cliente_id,
            fecha_vencimiento__gte=dia,
            fecha_vencimiento__lte=dia + timedelta(days=dias),
        )
        .select_related("poliza__cliente", "poliza__aseguradora", "poliza__ramo__ramo_principal")
        .order_by("fecha_vencimiento", "poliza__numero", "numero")
    )


def _linea_de(cuota: Cuota) -> str:
    """CA-8: «• Póliza 123 de Autos (ABC123, XYZ789) con Sura: $ 250.000, vence el …»."""
    poliza = cuota.poliza
    vehiculos = placas(poliza)
    detalle = f" ({', '.join(vehiculos)})" if vehiculos else ""
    linea = (
        f"• Póliza {poliza.numero} de {polizas.nombre_ramo(poliza.ramo)}{detalle} con "
        f"{poliza.aseguradora.nombre}: {pesos(cuota.saldo)}, vence el "
        f"{fecha_larga(cuota.fecha_vencimiento)}"
    )
    if cuota.numero_recibo_aseguradora:
        linea += f". Recibo {cuota.numero_recibo_aseguradora}"
    link = (poliza.aseguradora.link_pago or "").strip()
    if link:
        linea += f". Link: {link}"
    return linea


def de_cliente(usuario, cliente_id: int, dias: int | None = None) -> Mensaje:
    """`GET /api/cobros/clientes/{id}/recordatorio`: un solo mensaje con las cuotas por vencer
    del cliente en los próximos días (CA-8)."""
    dia = polizas.hoy()
    dias = DIAS_PROXIMOS if dias is None else dias
    lista = _cuotas_del_cliente(usuario, cliente_id, dia, dias)
    if not lista:
        raise ReglaDeNegocio("sin_cuotas", MENSAJE_SIN_CUOTAS.format(dias=dias))
    cliente = lista[0].poliza.cliente
    valores = {
        "cliente": cliente.nombre,
        "asesor": _nombre_de(usuario),
        "agencia": settings.AGENCIA_NOMBRE,
        "polizas": "\n".join(_linea_de(c) for c in lista),
        "total": pesos(sum((c.saldo for c in lista), CERO)),
    }
    sin_link = sorted(
        {c.poliza.aseguradora.nombre for c in lista if not (c.poliza.aseguradora.link_pago or "")}
    )
    avisos = [f"{MENSAJE_SIN_LINK}: {', '.join(sin_link)}"] if sin_link else []
    texto = rellenar(_texto(Clave.VARIAS_POLIZAS)[0], valores)
    return _mensaje(cliente, Clave.VARIAS_POLIZAS, texto, [c.pk for c in lista], avisos)


# --- registro del envío (CA-6, RN-2) --------------------------------------------------------


@transaction.atomic
def registrar_envio(
    usuario, cuota_ids: list[int], plantilla: str, confirmar: bool = False, request=None
) -> dict:
    """`POST /api/cobros/recordatorios`: la persona abrió WhatsApp con el mensaje.

    Deja un `RecordatorioCobro` por cuota y una gestión «Recordatorio enviado» por póliza.
    """
    verificar_permiso(usuario, "cobros.registrar", request=request)
    if not cuota_ids:
        raise ValidationError({"cuotas": "Elige al menos una cuota"})
    lista = [_cuota_visible(usuario, pk) for pk in dict.fromkeys(cuota_ids)]
    clientes = {c.poliza.cliente_id for c in lista}
    if len(clientes) != 1:
        raise ValidationError({"cuotas": "Las cuotas deben ser del mismo cliente"})
    cliente = lista[0].poliza.cliente
    if _motivo_bloqueo(cliente):
        raise ReglaDeNegocio("sin_autorizacion", MENSAJE_SIN_AUTORIZACION)
    previo = _ultimo_envio([c.pk for c in lista], plantilla)
    if previo is not None and not confirmar:
        dia = previo.astimezone().strftime("%d/%m/%Y")
        raise ReglaDeNegocio("ya_enviado", MENSAJE_YA_ENVIADO.format(fecha=dia))
    nombre = Clave(plantilla).label
    por_poliza: dict[int, list[Cuota]] = {}
    for cuota in lista:
        guardar(
            RecordatorioCobro(cuota=cuota, plantilla=plantilla, valor=cuota.saldo),
            usuario,
        )
        por_poliza.setdefault(cuota.poliza_id, []).append(cuota)
    for de_la_poliza in por_poliza.values():
        poliza = de_la_poliza[0].poliza
        etiquetas = ", ".join(str(c.numero) for c in de_la_poliza)
        valor = sum((c.saldo for c in de_la_poliza), CERO)
        observacion = f"{nombre} por WhatsApp · cuota {etiquetas} · {pesos(valor)}"
        gestion = guardar(
            GestionCobro(
                poliza=poliza,
                canal=GestionCobro.Canal.WHATSAPP,
                resultado=GestionCobro.Resultado.RECORDATORIO_ENVIADO,
                observacion=observacion,
            ),
            usuario,
        )
        registrar_evento(
            usuario,
            Bitacora.Accion.CREAR,
            poliza,
            resumen=f"Recordatorio enviado por WhatsApp: {nombre.lower()}",
            datos={
                "tipo": "cobro",
                "gestion_id": gestion.pk,
                "resultado": gestion.resultado,
                "plantilla": plantilla,
                "cuotas": [c.pk for c in de_la_poliza],
            },
        )
    return {"registrados": len(lista), "plantilla": plantilla}


# --- número de recibo de la aseguradora (CA-4b) ---------------------------------------------


@transaction.atomic
def cambiar_recibo(usuario, cuota_id: int, numero: str, request=None) -> Cuota:
    """`PATCH /api/cobros/cuotas/{id}/recibo`: el recibo que la aseguradora generó ese mes."""
    verificar_permiso(usuario, "cobros.registrar", request=request)
    visibles = polizas.polizas_visibles(usuario)
    cuota = Cuota.objects.select_for_update().get(pk=cuota_id, poliza__in=visibles)
    numero = " ".join((numero or "").split())
    antes = cuota.numero_recibo_aseguradora
    if numero == antes:
        return cuota
    cuota.numero_recibo_aseguradora = numero
    guardar(cuota, usuario)
    resumen = (
        f"Recibo de la aseguradora de la cuota {cuota.numero}: {numero}"
        if numero
        else f"Quitó el recibo de la aseguradora de la cuota {cuota.numero}"
    )
    registrar_evento(
        usuario,
        Bitacora.Accion.EDITAR,
        cuota.poliza,
        resumen=resumen,
        datos={
            "tipo": "recibo_aseguradora",
            "cuota_id": cuota.pk,
            "cambios": {"numero_recibo_aseguradora": {"antes": antes, "despues": numero}},
        },
    )
    return cuota
