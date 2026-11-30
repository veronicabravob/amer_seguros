## 1. Modelo y migraciones

- [x] 1.1 `PagoComisionAseguradora` y `AplicacionComision` (cobros 0003) (D1); verificar con `makemigrations --check` y una prueba de ida y vuelta de la migración

## 2. Lógica

- [x] 2.1 `apps/comisiones/causacion.py`: proporción de la comisión y causada por cuota (telescópica, residuo en la última); el giro neto de HU-035 la usa (D2); verificar con pytest (bordes: cero, total 0, tope, redondeo)
- [x] 2.2 `apps/cobros/comisiones.py`: causada (amer y aseguradora, sin `sin_dato`, reversos netos), cobrada (pagos y giros netos registrados), resumen y detalle (D2, D3); verificar con pytest (CA-1, CA-2, HU-039, giro neto y su anulación)
- [x] 2.3 Registrar pago: selección, parcial, todo, todo con valor (más antiguo primero), cobrado de más siempre incluido, bloqueo, consecutivo, bitácora (D4, D5, D8); verificar con pytest (CA-3, recibo anulado después de cobrar)
- [x] 2.4 Anular pago (D6), endpoints, acciones `comisiones.cobrar` y `comisiones.anular` (D7, D9) y limpieza de la importación; verificar con pytest de endpoints, de la matriz y de la limpieza

## 3. Frontend

- [x] 3.1 Pestaña Comisiones por cobrar: resumen e historial de pagos (D10); verificar con Vitest
- [x] 3.2 Detalle por aseguradora con selección, parcial, todo (con valor recibido) y modal (D10); verificar con Vitest
- [x] 3.3 Comprobante imprimible con anulación (D6, D10); verificar con Vitest

## 4. Documentación y cierre

- [x] 4.1 `docs/hu/HU-036-comisiones-por-cobrar.md` implementada, README de HU, backlog, README del proyecto y notas en HU-037
- [x] 4.2 `e2e/specs/hu-036-comisiones-por-cobrar.spec.ts` con un `test()` por Scenario; ajustar HU-001/HU-002/HU-020/HU-033/HU-034/HU-035 si cambian
- [ ] 4.3 Gate completo (ruff, makemigrations, pytest con cobertura, oxlint, tsc, build, Vitest, openspec validate, Playwright) — pendiente: HU-036 E2E 10/10 en verde; la corrida de HU-001/HU-002/HU-020/HU-033/HU-034/HU-035 dio 81 en verde y 4 caídas del navegador por falta de memoria (20 sin correr), y la suite completa no se corrió
- [x] 4.4 Archivar el cambio y fusionar las specs
