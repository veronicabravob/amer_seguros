# HU-015 — Cálculo de prima, IVA y comisión

## Why

La liquidación es el mayor riesgo del producto: si está mal, la agencia cobra o paga mal. Hoy sólo
existe una aproximación dentro de la semilla de pólizas (`apps/polizas/seed.py`) y otra en el
prototipo (`app/src/data/helpers.ts`, IVA 19 % y comisión 30 % fijos). Este cambio lleva el
cálculo a un único servicio del backend, alimentado con la configuración real del ramo y de la
aseguradora, auditable y congelado con la póliza. HU-014 (asistente de emisión) lo consume.

## What Changes

- **Servicio de liquidación** `apps/polizas/liquidacion.py`: función pura con `Decimal` que
  descompone la prima (desde la prima neta o desde el total con IVA incluido), calcula IVA de la
  prima y de los gastos, total a pagar, comisión de la agencia, retenciones de la aseguradora y
  comisión neta, con redondeo explícito al peso (ROUND_HALF_UP).
- **Propuesta de valores** desde el ramo y la aseguradora: % IVA de la aseguradora (cero si el
  ramo no aplica IVA), % comisión de `comision_aplicable` y gastos por defecto del ramo para esa
  aseguradora.
- **Endpoint** `POST /api/polizas/liquidar` (`polizas.crear`): previsualiza sin guardar.
- **Ramo**: nueva marca `aplica_iva` ("El ramo aplica IVA a la prima", por defecto sí) con su
  interruptor en el formulario del ramo; la semilla la apaga en Vida.
- **Póliza**: guarda también los porcentajes y valores de las retenciones y la comisión neta
  (RN-3, congelado). El detalle los muestra a quien tiene `comisiones.ver`.
- **Semilla de pólizas**: usa el servicio real (modo total con IVA incluido) en lugar de su
  cálculo propio; Berkley queda con retención y ICA de ejemplo.

## Capabilities

### New Capabilities
- `liquidacion-polizas`: descomposición de la prima, IVA, gastos, comisión, retenciones,
  redondeo, formato de moneda, rechazo de primas no válidas y congelado de la liquidación.

### Modified Capabilities
- `ramos`: marca "aplica IVA a la prima".
- `polizas`: la tarjeta de valores del detalle muestra retenciones y comisión neta.

## Impact

**Código nuevo**
- `api/apps/polizas/liquidacion.py`, `api/apps/polizas/tests/test_liquidacion.py`,
  `api/apps/polizas/tests/test_liquidar_api.py`, migraciones `catalogos/0003`, `polizas/0002`.
- `e2e/specs/hu-015-calculo-prima.spec.ts`.

**Código modificado**
- `api/apps/catalogos/{models,schemas,seed}.py`, `api/apps/polizas/{models,schemas,services,api,seed}.py`.
- `app/src/api/{polizas,ramos}.ts`, `app/src/pages/config/RamoFormPage.tsx`,
  `app/src/pages/polizas/PolizaDetailPage.tsx`, `app/src/data/helpers.ts` (`pesos()`).

**No se toca**
- La interfaz del asistente (HU-014 la conecta), el reparto con el vendedor (HU-018) ni la
  financiación.
