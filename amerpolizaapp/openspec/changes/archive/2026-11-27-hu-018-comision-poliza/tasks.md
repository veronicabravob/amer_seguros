## 1. Backend

- [x] 1.1 Cálculo puro `liquidar_vendedor` (D2) con 100 % de ramas; verificar con pytest (bordes: cero, redondeo, tope, IVA de agencia)
- [x] 1.2 Campos `vendedor_*` en la póliza y migración `0005`; `congelar` en la emisión y la semilla (D1, D3, D4); verificar con pytest y `makemigrations --check`
- [x] 1.3 `GET /api/polizas/{id}/comision` y `GET /api/comisiones` (D5, D6) sólo con `comisiones.ver`; verificar el contrato (200, 401, 403, 404, 422)

## 2. Frontend

- [x] 2.1 `app/src/api/comisiones.ts`; verificar con Vitest
- [x] 2.2 Tarjeta "Comisión del vendedor" en el detalle; verificar con Vitest
- [x] 2.3 `ComisionesPage.tsx` con vendedor, rango, tabla y total; verificar con Vitest

## 3. Cierre

- [x] 3.1 `e2e/specs/hu-018-comision-poliza.spec.ts` con un `test()` por Scenario
- [x] 3.2 Gate completo
- [x] 3.3 Archivar el cambio y fusionar las specs
