# HU-053 — Siniestros: número de radicado y observación de la gestión

## Why

AMER (02-dic): «Siniestros – validar la posibilidad de incluir columna de número de radicado y
observación (en esta para escribir qué ha pasado en la gestión)». Hoy el siniestro sólo tiene
ocurrencia, descripción, valor y estado: el radicado ante la aseguradora y el seguimiento («se
enviaron fotos», «perito asignado») se llevan por fuera de la aplicación.

## What Changes

- **Siniestro**: `numero_radicado` (opcional, hasta 40, sin espacios repetidos) y `observacion`
  (texto de la gestión, hasta 2000). El radicado se puede escribir al registrar.
- **Pestaña Siniestros**: columnas «N.º radicado» y «Observación» (recortada a una línea, con el
  texto completo al pasar el cursor y «Ver más»). En cada fila, el botón de gestión abre el diálogo
  con ambos campos; quien puede editar la póliza (`polizas.editar` y `exigir_edicion`) los cambia,
  los demás sólo consultan.
- **Trazabilidad**: cada cambio de radicado u observación queda en `EdicionSiniestro` (valor
  anterior, nuevo, quién y cuándo; inmutable) y en la actividad de la póliza («Siniestro N.º 1:
  actualizó observación»). El diálogo muestra el «Historial de la gestión», así que reescribir la
  observación no borra lo anterior.
- **API**: `PATCH /api/siniestros/{id}` `{numero_radicado?, observacion?}` (sólo cambia lo que
  llega); `SiniestroOut` con `numero_radicado`, `observacion` y `ediciones`; `SiniestroIn` acepta
  ambos campos opcionales.
- No hay exportación de siniestros en la aplicación: no hay otro lugar donde agregarlos.

## Capabilities

### New Capabilities

(ninguna)

### Modified Capabilities

- `siniestros`: número de radicado y observación de la gestión con su historial.

## Impact

- Migración `polizas/0023_hu053_radicado_y_observacion_siniestro` (dos columnas con valor por
  omisión vacío y la tabla `EdicionSiniestro`).
- `api/apps/polizas/{models,siniestros,api_expediente,schemas_expediente}.py`.
- `app/src/api/expediente.ts`, `app/src/pages/polizas/expediente/SiniestrosTab.tsx`.
