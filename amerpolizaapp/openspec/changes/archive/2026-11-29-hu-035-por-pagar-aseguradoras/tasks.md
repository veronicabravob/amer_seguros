## 1. Modelo y migraciones

- [x] 1.1 `GiroAseguradora` y `DetalleGiro` (cobros 0002) y `Aseguradora.gira_neto` (catalogos 0009) (D1); verificar con `makemigrations --check` y una prueba de ida y vuelta de la migración

## 2. Lógica

- [x] 2.1 `apps/cobros/giros.py`: pendiente por aplicación y por cuota, resumen por aseguradora, exclusión de `aseguradora` y `sin_dato` (D2); verificar con pytest (CA-1, CA-2, HU-039)
- [x] 2.2 Registrar giro: selección, parcial, todo, reparto por aplicación, saldo a favor siempre incluido, bloqueo, consecutivo, bitácora (D3, D5, D8); verificar con pytest (CA-3, recibo anulado después de girar)
- [x] 2.3 Giro neto de comisión (D4) y anulación de giros (D6); verificar con pytest (CA-4)
- [x] 2.4 Endpoints, acciones `giros.registrar` y `giros.anular`, `gira_neto` en aseguradoras (D7, D9); verificar con pytest de endpoints y de la matriz

## 3. Frontend

- [x] 3.1 Pestaña Por pagar a aseguradoras: resumen e historial de giros (D10); verificar con Vitest
- [x] 3.2 Detalle por aseguradora con selección, parcial, todo y modal de giro (D10); verificar con Vitest
- [x] 3.3 Comprobante imprimible con anulación e interruptor «Gira neto de comisión» en la aseguradora (D4, D10); verificar con Vitest

## 4. Documentación y cierre

- [x] 4.1 `docs/hu/HU-035-por-pagar-aseguradoras.md` implementada, README de HU, backlog y nota en HU-036/HU-037
- [x] 4.2 `e2e/specs/hu-035-por-pagar-aseguradoras.spec.ts` con un `test()` por Scenario; ajustar HU-020/HU-033/HU-034 si cambian
- [ ] 4.3 Gate completo (ruff, makemigrations, pytest con cobertura, oxlint, tsc, build, Vitest, openspec validate, Playwright) — pendiente: la suite completa de Playwright se interrumpió por falta de memoria del equipo (HU-035, HU-001, HU-002, HU-020, HU-033 y HU-034 en verde)
- [x] 4.4 Archivar el cambio y fusionar las specs
