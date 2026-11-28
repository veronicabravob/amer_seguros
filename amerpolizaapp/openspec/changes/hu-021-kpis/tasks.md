## 1. Backend

- [ ] 1.1 Crear `apps.tablero` con `cartera`, `cierre_mes_anterior`, `condiciones`, `variacion` y `kpis` (D1–D4); verificar cada indicador, el comparativo, la omisión sin historia, el alcance por rol y una sola consulta
- [ ] 1.2 Cambiar `dashboard.ver` del Asesor a alcance `propias` en la matriz y su prueba
- [ ] 1.3 Exponer `GET /api/dashboard/kpis` (D5); verificar contrato, 401 y los cuatro perfiles

## 2. Frontend

- [ ] 2.1 `app/src/api/tablero.ts` y `millones()` en `helpers.ts`
- [ ] 2.2 Conectar las cuatro tarjetas de `DashboardPage.tsx` (D6); Vitest de valores, variación, omisión, formato y error

## 3. Cierre

- [ ] 3.1 `e2e/specs/hu-021-kpis.spec.ts` con un `test()` por Scenario
- [ ] 3.2 Gate: ruff, makemigrations, pytest con cobertura, lint, tsc, Vitest, build, `openspec validate --strict` y la suite e2e completa
- [ ] 3.3 Archivar el cambio y crear `openspec/specs/tablero-indicadores/spec.md`
