# HU-051 (ajuste 06-dic) — La fecha de expedición queda libre frente al inicio

## Why

AMER pidió por audio de WhatsApp (06-dic): «la fecha de expedición se deje modificar como hacia
atrás; ejemplo, la fecha de inicio es el 30 de noviembre pero se expidió el 5 de diciembre, y hay
una validación que dice que la fecha de expedición no puede ser mayor a la fecha de inicio; dejar
libre esa fecha de expedición, que se pueda colocar cualquiera». En la práctica las aseguradoras
expiden pólizas y anexos cuya vigencia ya empezó, y la regla impedía registrarlos con la fecha real.

## What Changes

- **Póliza (emisión y renovación)**: se retira la regla «la fecha de expedición no puede ser
  posterior al inicio» (HU-014 RN-2) del modelo, del API y del paso 4 del asistente (validación y
  `max` del calendario). La fecha sigue **obligatoria** (HU-051) y con año entre 1900 y 2100
  (HU-048).
- **Anexo (HU-054)**: se retiran «la expedición no puede ser posterior a la de inicio» y «no puede
  ser anterior a la expedición de la póliza». Sigue obligatoria y con año 1900–2100.
- **Importación de cartera**: ya no avisa «Expedición posterior al inicio de vigencia» y el anexo
  importado conserva la expedición del archivo aunque sea posterior a su inicio.

## Capabilities

### New Capabilities

(ninguna)

### Modified Capabilities

- `emision-polizas`: «Vigencia coherente» y «Fecha de expedición obligatoria» sin la regla de
  expedición no posterior al inicio.
- `anexos-poliza`: «Fecha fuera de la vigencia» sin las reglas de expedición frente al inicio y a la
  expedición de la póliza.

## Impact

- `api/apps/polizas/models.py` (`Poliza.clean`), `anexos.py` (`_validar_fechas`), `schemas.py`
  (descripción), `api/apps/importacion/polizas.py` y `anexos.py`.
- `app/src/api/emision.ts` (`validarPaso(4)`), `PolizaCreatePage.tsx` (sin `max`).
- Pruebas: pytest de modelo, emisión y anexos; Vitest del asistente y de anexos; E2E de HU-051
  (CA-3) y HU-054 (fechas).
- Sin migraciones.
