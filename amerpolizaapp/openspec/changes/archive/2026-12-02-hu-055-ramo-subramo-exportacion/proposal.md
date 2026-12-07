# HU-055 — Ramo principal y subramo en columnas separadas en la exportación

## Why

AMER pidió el 02-dic que en la base exportable el ramo principal y el subramo salgan en columnas
separadas para armar tablas dinámicas. Hoy la columna «Ramo» repite el principal («Autos/Vehículos
· Livianos») junto a «Ramo principal».

## What Changes

- **BREAKING (archivo)** La columna «Ramo» de la exportación de pólizas pasa a llamarse «Subramo» y
  trae sólo el subramo del catálogo. Si el subramo repite el principal (Salud · Salud), trae ese
  mismo nombre, nunca vacío.
- No cambia el asistente de emisión ni el listado: el catálogo ya separa principal y subramo.

## Capabilities

### New Capabilities

(ninguna)

### Modified Capabilities

- `exportaciones`: el ramo principal y el subramo van en columnas separadas.

## Impact

- Backend: `apps/exportaciones/columnas.py` y `services.py`; sus pruebas.
- E2E: `hu-042-exportar-por-fechas.spec.ts` (encabezado nuevo).
