"""Motor de acciones masivas (HU-024, design D3–D5).

Una acción masiva se aplica a una lista de registros en **una sola petición** y devuelve el
resultado de cada identificador: un registro que falla no impide procesar los demás (CA-5).

Cada app registra sus acciones desde su `AppConfig.ready()`::

    from apps.core.lotes import AccionMasiva, registrar

    registrar(AccionMasiva(
        modulo="polizas",
        clave="enviar_aviso",
        etiqueta="Enviar aviso",
        permiso="notificaciones.enviar",          # acción de la matriz de HU-020 (RN-2)
        consulta=polizas_visibles,                # (usuario) -> QuerySet de lo que puede ver
        ejecutar=preparar_aviso_manual,           # (usuario, registro, lote) -> None | función
    ))

`ejecutar` lanza `ReglaDeNegocio` (o `ValidationError`) con un mensaje legible cuando el registro
no puede procesarse; ese mensaje es el motivo que ve el usuario.

Trabajo fuera de la transacción (HU-046): si `ejecutar` devuelve una función, el motor la llama
**después** de confirmar la transacción del registro (como `transaction.on_commit`, pero sabiendo
si falló, para informarlo en el resultado). Ahí van las operaciones lentas o externas, como enviar
un correo, que no deben mantener una transacción abierta. `contexto` (opcional) es una fábrica de
*context manager* que envuelve todo el lote, p. ej. para reutilizar una conexión de correo.

Punto de extensión HU-016 (renovación masiva): el servicio ya existe
(`polizas.renovacion.renovar`) pero **no** se registra como acción masiva, porque cada renovación
exige el número de la póliza nueva que expide la aseguradora (y suele traer prima y valor
asegurado nuevos): no hay datos que aplicar igual a todo el lote. Cuando el producto defina de
dónde salen esos datos por póliza, se registra una `AccionMasiva("polizas", "renovar",
permiso="polizas.editar", …)` cuyo `ejecutar` llame a `renovacion.renovar` (que ya verifica
`exigir_edicion`) y se agrega a `ACCIONES_POLIZAS` del frontend.
"""

import logging
import uuid
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import QuerySet

from .excepciones import ReglaDeNegocio
from .models import Bitacora
from .permisos import verificar_permiso
from .services import registrar_evento

logger = logging.getLogger(__name__)

# D3 (decisión abierta 3): como máximo una página del listado (`TAM_MAXIMO`).
LIMITE_LOTE = 100

ENTIDAD_LOTE = "lote"
MOTIVO_NO_DISPONIBLE = "El registro no existe o no está disponible"
MOTIVO_INESPERADO = "No se pudo procesar el registro"

# Cómo se nombran los registros de cada módulo en el resumen del lote.
NOMBRES = {"polizas": ("póliza", "pólizas"), "clientes": ("cliente", "clientes")}


@dataclass(frozen=True)
class AccionMasiva:
    modulo: str
    clave: str
    etiqueta: str
    permiso: str
    consulta: Callable[..., QuerySet]
    # (usuario, registro, lote) -> None, o una función sin argumentos que el motor llama después
    # de confirmar la transacción del registro (HU-046).
    ejecutar: Callable[..., Callable[[], object] | None]
    contexto: Callable[[], AbstractContextManager] | None = None


_REGISTRO: dict[tuple[str, str], AccionMasiva] = {}


def registrar(accion: AccionMasiva) -> AccionMasiva:
    """Registra (o reemplaza) una acción masiva. Valida el permiso contra la matriz."""
    from apps.usuarios.permisos import validar_accion

    validar_accion(accion.permiso)
    _REGISTRO[(accion.modulo, accion.clave)] = accion
    return accion


def quitar(modulo: str, clave: str) -> None:
    """Quita una acción del registro (lo usan las pruebas)."""
    _REGISTRO.pop((modulo, clave), None)


def acciones_de(modulo: str) -> list[AccionMasiva]:
    return [a for (m, _), a in _REGISTRO.items() if m == modulo]


def obtener(modulo: str, clave: str) -> AccionMasiva:
    """La acción registrada o `ValidationError` en `accion` (422)."""
    accion = _REGISTRO.get((modulo, clave))
    if accion is None:
        raise ValidationError({"accion": "La acción masiva no existe"})
    return accion


def normalizar_ids(ids) -> list[int]:
    """Sin repetidos y en el orden recibido; entre 1 y `LIMITE_LOTE` (si no, 422 en `ids`)."""
    unicos = list(dict.fromkeys(int(i) for i in ids or []))
    if not unicos:
        raise ValidationError({"ids": "Selecciona al menos un registro"})
    if len(unicos) > LIMITE_LOTE:
        raise ValidationError(
            {"ids": f"Una acción masiva admite como máximo {LIMITE_LOTE} registros"}
        )
    return unicos


def _motivo(error: Exception) -> str:
    if isinstance(error, ReglaDeNegocio):
        return error.mensaje
    if isinstance(error, ValidationError):
        mensajes = error.messages
        return mensajes[0] if mensajes else MOTIVO_INESPERADO
    return MOTIVO_INESPERADO


def _plural(n: int, modulo: str) -> str:
    singular, plural = NOMBRES.get(modulo, ("registro", "registros"))
    return f"{n} {singular if n == 1 else plural}"


def ejecutar_lote(usuario, modulo: str, clave: str, ids, request=None) -> dict:
    """Aplica la acción `clave` del `modulo` a `ids` y devuelve el resultado por id (D3).

    - Acción desconocida o `ids` fuera de rango → `ValidationError` (422).
    - Sin el permiso de la acción → `AccesoNegado` (403, auditado) sin tocar ningún registro.
    - Cada registro corre en su propio `transaction.atomic()`: lo que haga un registro que
      falla se revierte y el resto sigue (CA-5).
    - Si `ejecutar` devuelve una función, se llama después de confirmar esa transacción; si
      falla, el registro queda como fallido con su motivo (lo ya confirmado no se revierte).
    - Un evento `accion_masiva` en la bitácora resume el lote (RN-3, D5).
    """
    accion = obtener(modulo, clave)
    ids = normalizar_ids(ids)
    verificar_permiso(usuario, accion.permiso, request=request)

    lote = uuid.uuid4().hex
    registros = accion.consulta(usuario).in_bulk(ids)
    resultados = []
    with accion.contexto() if accion.contexto else nullcontext():
        for pk in ids:
            registro = registros.get(pk)
            if registro is None:
                resultados.append({"id": pk, "ok": False, "motivo": MOTIVO_NO_DISPONIBLE})
                continue
            try:
                with transaction.atomic():
                    despues = accion.ejecutar(usuario, registro, lote)
                if callable(despues):
                    despues()  # fuera de la transacción del registro (HU-046)
            except (ReglaDeNegocio, ValidationError) as error:
                resultados.append({"id": pk, "ok": False, "motivo": _motivo(error)})
            except Exception:  # un registro no debe tumbar el lote (CA-5)
                logger.exception("Falló la acción masiva %s.%s sobre %s", modulo, clave, pk)
                resultados.append({"id": pk, "ok": False, "motivo": MOTIVO_INESPERADO})
            else:
                resultados.append({"id": pk, "ok": True, "motivo": None})

    procesados = sum(1 for r in resultados if r["ok"])
    fallidos = len(resultados) - procesados
    registrar_evento(
        usuario,
        Bitacora.Accion.ACCION_MASIVA,
        ENTIDAD_LOTE,
        lote,
        resumen=(
            f"Acción masiva «{accion.etiqueta}» sobre {_plural(len(ids), modulo)}: "
            f"{procesados} procesados, {fallidos} no"
        ),
        datos={
            "modulo": modulo,
            "accion": clave,
            "ids": ids,
            "procesados": [r["id"] for r in resultados if r["ok"]],
            "fallidos": [{"id": r["id"], "motivo": r["motivo"]} for r in resultados if not r["ok"]],
        },
    )
    return {
        "lote": lote,
        "accion": clave,
        "etiqueta": accion.etiqueta,
        "total": len(ids),
        "procesados": procesados,
        "fallidos": fallidos,
        "resultados": resultados,
    }
