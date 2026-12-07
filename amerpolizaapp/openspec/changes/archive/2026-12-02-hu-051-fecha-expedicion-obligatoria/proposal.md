# HU-051 — Fecha de expedición obligatoria al emitir y al renovar

## Why

AMER pidió (02-dic): «Necesito que la fecha de expedición en la creación de cada póliza también sea
obligatoria». Hoy el paso 4 del asistente la propone sola (hoy o el inicio, si es anterior) al pasar
del paso 3, el API la toma por omisión si no llega y el modelo, si sigue vacía, la calcula como
inicio − 8 días. El resultado es una fecha que nadie capturó: la expedición alimenta el listado
(etiqueta NUEVA), el tablero, las comisiones por vendedor y las exportaciones por fechas, así que
debe ser la que trae la carátula de la aseguradora.

## What Changes

- **Asistente (paso 4 «Vendedor y resumen»)**: «Fecha de expedición» lleva asterisco, llega
  **vacía** (ya no se propone hoy ni el inicio) y no se puede crear ni renovar la póliza sin ella:
  «La fecha de expedición es obligatoria». Se conserva «no puede ser posterior al inicio» y el campo
  limita el calendario al inicio de la vigencia.
- **API de emisión y renovación** (`POST /api/polizas`, `/con-documentos`, `/{id}/renovar` y
  `/{id}/renovar/con-documentos`): sin `fecha_expedicion` → 422 en `fecha_expedicion` con el mismo
  mensaje; con un año fuera de 1900–2100 → 422 (límite de HU-048). La propuesta de renovación no
  hereda ni propone la expedición.
- **Se queda igual**: la columna sigue admitiendo vacío (datos anteriores) y la importación de
  cartera (HU-039) sigue completando la que falte con inicio − 8 días; el modelo conserva ese
  respaldo para cualquier alta interna que no pase por la emisión. La póliza no tiene edición de la
  expedición, así que no hay forma de vaciarla después.

## Capabilities

### New Capabilities

(ninguna)

### Modified Capabilities

- `emision-polizas`: la fecha de expedición pasa a ser obligatoria y sin valor propuesto.
- `renovacion-polizas`: la renovación exige su propia fecha de expedición.

## Impact

- `api/apps/polizas/emision.py` (obligatoria en `campos_faltantes`, sin `expedicion_por_defecto`),
  `schemas.py` (descripción de `PolizaIn.fecha_expedicion`).
- `app/src/api/emision.ts` (`validarPaso` del paso 4), `PolizaCreatePage.tsx` (asterisco, sin
  autollenado, `max` al inicio).
- Pruebas: pytest de emisión, renovación, cartera y documentos (los datos de emisión llevan la
  fecha); Vitest del asistente; E2E nuevos `hu-051-fecha-expedicion.spec.ts` y los recorridos de
  emisión y renovación existentes que ahora la capturan.
- Sin migraciones.
