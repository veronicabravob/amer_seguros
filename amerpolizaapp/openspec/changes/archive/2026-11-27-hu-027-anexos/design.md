## Context

- `Poliza` guarda su liquidación congelada (HU-015 RN-3) y `liquidacion.liquidar(Entrada)` es el
  único lugar donde se calcula.
- HU-018 congela la comisión del vendedor al emitir (`comisiones.services.congelar`) y la consulta
  por periodo lee lo congelado por fecha de expedición.
- `MotivoPoliza.anexo` marca los motivos de anexo (HU-006); `/api/parametros/motivos?accion=anexo`
  ya los filtra.
- `services.contadores` devolvía 0 en anexos, archivos y siniestros (punto de extensión de HU-013).

## Goals / Non-Goals

**Goals:** registrar anexos con consecutivo, validar estado y fecha, recalcular la liquidación
cuando cambian valores y dejar los anteriores consultables.

**Non-Goals:** anular o revertir anexos, adjuntos del anexo (HU-028), aviso al cliente, prórroga
de la vigencia (ver D2).

## Decisions

### D1 — Modelo

`Anexo(ModeloAuditable)`: `poliza` (FK, `related_name="anexos"`), `numero` (entero, único por
póliza), `motivo` (FK `MotivoPoliza`, PROTECT), `fecha`, `descripcion`, `prima_neta` y
`valor_asegurado` nuevos (nulos = sin cambio), `liquidacion_anterior` y `liquidacion_nueva` (JSON,
vacío cuando no cambia valores). RN-1: el anexo nunca cambia el número de la póliza.

### D2 — Qué puede modificar un anexo (decisión abierta 1)

Prima neta y valor asegurado, como nombra la HU. La prórroga y las inclusiones se registran como
anexo descriptivo (motivo + descripción) sin cambiar la vigencia ni los asegurados; cambiar la
vigencia queda para una decisión del producto.

### D3 — Numeración (decisión abierta 3)

Consecutivo simple por póliza (1, 2, 3…), calculado dentro de la transacción con la póliza
bloqueada y respaldado por un `UniqueConstraint(poliza, numero)`. La interfaz lo muestra como
"N.º 1".

### D4 — Cuándo se admite un anexo (CA-4, decisión abierta 4)

Sólo pólizas en vigor: `estado = Vigente` y `fecha_fin ≥ hoy` (incluye Por vencer). Vencida,
Cancelada o Renovada → `409 poliza_no_vigente` con la razón. El detalle trae
`anexos: {disponible, motivo}` para deshabilitar el botón con la explicación.

### D5 — Fecha (CA-5)

`fecha_inicio ≤ fecha ≤ fecha_fin` de la póliza; fuera → `422` en `fecha`.

### D6 — Nueva liquidación (RN-3, CA-3)

Si el anexo trae prima neta o valor asegurado distintos de los actuales se liquida de nuevo con
`liquidacion.liquidar` sobre la prima neta resultante y con los porcentajes **congelados en la
póliza** (IVA, gastos de expedición, comisión y retenciones; el contrato es el mismo, a diferencia
de la renovación de HU-016, que toma los vigentes). La liquidación guardada no se edita campo a
campo: se reemplaza por la nueva y la anterior queda en el anexo (`liquidacion_anterior`) y en el
evento de la actividad (`cambios` con antes/después). Sin cambio de valores no hay liquidación
nueva.

### D7 — Comisión del vendedor (decisión abierta 2)

El anexo **no** vuelve a congelar la comisión del vendedor: HU-018 la congela al emitir y la
consulta por periodo la lee por fecha de expedición; recalcularla movería dinero ya liquidado de un
periodo. La comisión de la agencia sí cambia porque es parte de la liquidación (HU-015). Si el
producto quiere comisión adicional del vendedor por anexo, se propone aparte.

### D8 — Permisos

Consultar: `polizas.ver`. Registrar: `polizas.editar` sobre esa póliza (`services.exigir_edicion`:
el Administrador todas, el asesor sólo las suyas; 403 auditado). Sin cambios en la matriz.

### D9 — API

| Método | Ruta | Permiso | Respuestas |
|---|---|---|---|
| GET | `/api/polizas/{id}/anexos` | `polizas.ver` | 200 lista (más reciente primero) |
| POST | `/api/polizas/{id}/anexos` | `polizas.editar` | 201, 403, 404, 409, 422 |

Los endpoints del expediente viven en `apps/polizas/api_expediente.py`, montado también en
`/api/polizas`, para no crecer `api.py`.

## Risks / Trade-offs

- Recalcular con los porcentajes congelados puede diferir de la configuración actual del ramo:
  es intencional (el contrato no cambió).
