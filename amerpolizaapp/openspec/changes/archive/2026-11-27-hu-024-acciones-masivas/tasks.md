## 1. Backend

- [x] 1.1 Acción de bitácora `accion_masiva` y migración `core.0003` (D5)
- [x] 1.2 Motor `apps/core/lotes.py` (D3, D4): registro, validación, permiso, resultado por id, punto de guardado por registro y evento del lote; pytest con una acción de prueba
- [x] 1.3 `POST /api/polizas/acciones-masivas` y `POST /api/clientes/acciones-masivas`; inventario de permisos de HU-020

## 2. Frontend

- [x] 2.1 `app/src/data/seleccion.ts` y `app/src/api/lotes.ts` con Vitest
- [x] 2.2 `components/seleccion/` (barra, confirmación, resultado, aviso) con Vitest
- [x] 2.3 Conectar `PolizasListPage.tsx` y `ClientesListPage.tsx` (D1, D2, D6) con Vitest

## 3. Cierre

- [x] 3.1 `e2e/specs/hu-024-acciones-masivas.spec.ts`: CA-1, CA-2, CA-3, CA-6 y RN-1
- [x] 3.2 Gate: ruff, makemigrations, pytest con cobertura, lint, tsc, Vitest, build, `openspec validate --strict` y la suite e2e completa
- [x] 3.3 Archivar el cambio y crear la spec `acciones-masivas`
