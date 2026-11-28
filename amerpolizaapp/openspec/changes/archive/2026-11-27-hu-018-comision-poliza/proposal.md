# HU-018 — Comisión liquidada por póliza

## Why

La agencia liquida lo que le paga a cada vendedor por fuera del sistema. Con la liquidación de la
póliza (HU-015) y el esquema del vendedor (HU-017), este cambio calcula cuánto le corresponde al
vendedor por cada póliza, lo congela al emitir y permite sumar el periodo.

## What Changes

- **Cálculo** puro de la comisión del vendedor (`apps/comisiones/calculo.py`): base del esquema,
  porcentaje del año de vigencia, retención e ICA sobre la comisión bruta, neto con tope en 0 e IVA
  sólo para vendedores que son agencia.
- **Congelado** en la póliza al emitir (13 campos `vendedor_*`, migración `0005`); cambiar el
  esquema después no toca lo emitido. La semilla también los congela.
- **Endpoints** `GET /api/polizas/{id}/comision` y `GET /api/comisiones?vendedor=&desde=&hasta=`,
  sólo con `comisiones.ver`.
- **Pantallas**: tarjeta "Comisión del vendedor" en el detalle de la póliza y pantalla nueva
  "Comisiones por vendedor" en Configuración (`/configuracion/comisiones`).

## Capabilities

### New Capabilities
- `comisiones`: comisión del vendedor por póliza, congelado y consulta por periodo.

## Impact

- Nuevo: `apps/comisiones/calculo.py`, `services.py`, router `/api/comisiones`, migración
  `polizas/0005`, `app/src/api/comisiones.ts`, `ComisionesPage.tsx`,
  `e2e/specs/hu-018-comision-poliza.spec.ts`.
- Modificado: `apps/polizas` (modelo, emisión, semilla, router), `config/api.py`, `App.tsx`,
  `ConfigPanelPage.tsx`, `PolizaDetailPage.tsx`.
