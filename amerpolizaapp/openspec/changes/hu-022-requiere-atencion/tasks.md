## 1. Backend

- [ ] 1.1 `services.atencion` con tipos, orden, límite, acción por fila y "Ver todo" (D1–D4); puntos de extensión `renovaciones_en_curso` y `cobros_pendientes`; verificar orden, límite, clasificación, acción por permiso, alcance y salida de la renovada
- [ ] 1.2 Exponer `GET /api/dashboard/atencion` (D5); verificar contrato y 401

## 2. Frontend

- [ ] 2.1 `obtenerAtencion()`, `destinoDeAccion()` y `rutaRenovacion()` en `app/src/api/tablero.ts`
- [ ] 2.2 Conectar el bloque de `DashboardPage.tsx` (D6); Vitest de filas, semáforo, acciones, vacío, "Ver todo" y error

## 3. Cierre

- [ ] 3.1 `e2e/specs/hu-022-requiere-atencion.spec.ts` con un `test()` por Scenario
- [ ] 3.2 Gate: ruff, makemigrations, pytest con cobertura, lint, tsc, Vitest, build, `openspec validate --strict` y la suite e2e completa
- [ ] 3.3 Archivar el cambio y crear `openspec/specs/bandeja-atencion/spec.md`
