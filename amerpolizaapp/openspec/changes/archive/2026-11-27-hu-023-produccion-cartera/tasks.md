## 1. Backend

- [x] 1.1 `produccion` y `cartera_por_ramo` (D1–D4); verificar meses vacíos, borde de año, unidad, alcance, orden, empates, proporción y comisión por permiso
- [x] 1.2 Exponer `GET /api/dashboard/produccion` y `GET /api/dashboard/cartera-ramo` (D5); verificar contrato, 401 y 422

## 2. Frontend

- [x] 2.1 `obtenerProduccion()` y `obtenerCarteraRamo()` en `app/src/api/tablero.ts`
- [x] 2.2 Conectar el gráfico y la lista de `DashboardPage.tsx` (D6); Vitest de serie, resaltado, ceros, accesibilidad, orden, proporción y comisión

## 3. Cierre

- [x] 3.1 `e2e/specs/hu-023-produccion-cartera.spec.ts` con un `test()` por Scenario
- [x] 3.2 Gate: ruff, makemigrations, pytest con cobertura, lint, tsc, Vitest, build, `openspec validate --strict` y la suite e2e completa
- [x] 3.3 Archivar el cambio y fusionar la spec `tablero-indicadores`
