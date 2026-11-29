## 1. Modelo y migraciones

- [ ] 1.1 `ReciboCaja` y `CuadreCaja` en `apps.cobros` (migración 0001), `PagoCobro.recibo` y `PagoCobro.reversa_de` con la restricción de signo y `AplicacionPago.valor ≠ 0` (polizas 0013) (D1, D5); verificar con `makemigrations --check` y una prueba de ida y vuelta de la migración

## 2. Lógica

- [ ] 2.1 `apps/cobros/recibos.py`: consecutivo por sede con bloqueo, sede del recibo, emisión desde `registrar_pago` sólo con `recibido_por = amer` (D2–D4); verificar con pytest (CA-1, CA-2, consecutivo por sede, sin sede)
- [ ] 2.2 Anulación con pagos de reverso a las mismas cuotas, `sincronizar` conserva cuotas con aplicaciones, eventos en la bitácora y la póliza (D5, D8); verificar con pytest (saldo, `valor_pagado` = Σ aplicaciones, doble anulación, regeneración)
- [ ] 2.3 `apps/cobros/caja.py`: caja en curso, totales por medio, anulaciones pendientes, cierre con diferencia y observación, una caja por sede y día (D6); verificar con pytest (CA-3, anulación después del cierre en el cuadre siguiente)
- [ ] 2.4 Endpoints de recibos, caja y cuadres; acciones `caja.cuadrar` y `caja.anular` en la matriz; `PagoOut` con recibo y reverso (D7, D9); verificar con pytest de endpoints y de la matriz

## 3. Frontend

- [ ] 3.1 Pestañas navegables en `/cobros`, página Recibos y caja con caja en curso, cierre, cuadres y listado (D10); verificar con Vitest
- [ ] 3.2 Detalle imprimible del recibo (anular con motivo) y del cuadre; hoja de impresión (D10); verificar con Vitest
- [ ] 3.3 Modal de pago con el recibo emitido y bitácora con recibo, anulado y reverso (D4, D5); verificar con Vitest

## 4. Documentación y cierre

- [ ] 4.1 `docs/hu/HU-034-recibos-cuadre-caja.md` implementada y backlog
- [ ] 4.2 `e2e/specs/hu-034-recibos-cuadre-caja.spec.ts` con un `test()` por Scenario; ajustar HU-020, HU-029 y HU-033
- [ ] 4.3 Gate completo (ruff, makemigrations, pytest con cobertura, oxlint, tsc, build, Vitest, openspec validate, Playwright completo)
- [ ] 4.4 Archivar el cambio y fusionar las specs
