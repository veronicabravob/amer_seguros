## 1. Backend

- [x] 1.1 Modelos `GestionCobro` y `PagoCobro` inmutables y migración (D1)
- [x] 1.2 `cobros.py`: estado y saldo (D3, D4), gestiones (D2, D5), pagos con tope (RN-3) y `con_cobro_pendiente` (CA-5); verificar con pytest
- [x] 1.3 Matriz: `cobros.ver` para el Asesor comercial (D6); endpoints (D7) e inventario de permisos

## 2. Frontend

- [x] 2.1 Pestaña "Bitácora de cobro" con estado, saldo, línea de tiempo y modales; oculta sin `cobros.ver`; verificar con Vitest

## 3. Cierre

- [x] 3.1 `e2e/specs/hu-029-bitacora-cobro.spec.ts` con un `test()` por Scenario
- [x] 3.2 Gate completo
- [x] 3.3 Archivar el cambio y fusionar las specs
