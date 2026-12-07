## Context

`exportaciones/columnas.py` arma las columnas de pólizas a partir de `polizas.services.fila`, cuyo
`ramo` es `nombre_ramo()` = «Principal · Subramo» (o sólo el principal si el subramo lo repite).
HU-042 agregó «Ramo principal». El modelo `Ramo` (HU-005) guarda `ramo_principal` y `subramo`
(obligatorio).

## Goals / Non-Goals

**Goals:** dos columnas limpias para tablas dinámicas.

**Non-Goals:** cambiar el listado, el detalle o el asistente (dos selectores); otros archivos (no
hay otras exportaciones con ramo).

## Decisions

- **D1 — «Subramo» = `ramo.subramo` tal cual.** Cuando repite el principal (Salud · Salud) se
  exporta igual («Salud») y no vacío: una tabla dinámica agruparía los vacíos como «(en blanco)» y
  el subramo del catálogo es obligatorio, así que siempre hay un valor. La columna conserva su
  posición (después de «Ramo principal»); la clave pasa de `ramo` a `subramo`.
- **D2 — Sin cambios en el asistente.** El pedido es del archivo; la póliza ya apunta a un ramo que
  sabe su principal y su subramo. Dos selectores serían otro cambio de interfaz sin beneficio para
  el informe.

## Risks / Trade-offs

- [Una plantilla que leía «Ramo»] → AMER confirmó en HU-042 que ninguna depende de los títulos; se
  actualizan las pruebas que lo leían.
