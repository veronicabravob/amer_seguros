## 1. Backend

- [x] 1.1 Ampliar el modelo `Cliente` (D1) con su migración; verificar que `makemigrations --check` no reporta pendientes
- [x] 1.2 Crear `documentos.py` con `normalizar_documento` por tipo (D2); verificar con pruebas de C.C., C.E., NIT y Pasaporte
- [x] 1.3 Implementar `crear_cliente`, los mínimos por tipo (D3), la unicidad del documento, la autorización de datos (D5), `puede_notificar` y `marcar_cliente_por_poliza_vigente` (D4); verificar con pruebas de cada regla
- [x] 1.4 Implementar los borradores (D6) y excluirlos de `_base()`; verificar que no aparecen en el listado ni en los seleccionables y que se completan
- [x] 1.5 Exponer `POST /api/clientes`, `GET /api/clientes/validar-documento` y los endpoints de borradores con `ROLES_EDICION`; verificar con pruebas de contrato (201, 200, 204, 403, 404, 409, 422)

## 2. Frontend

- [x] 2.1 Ampliar `app/src/api/clientes.ts` (D8); verificar `validarCliente` con Vitest
- [x] 2.2 Conectar `ClienteFormPage.tsx` al API (alta, borrador, retomar, validación en vivo del documento, confirmación al cancelar) y el acceso a borradores del listado; verificar con Vitest

## 3. Cierre

- [x] 3.1 Escribir `e2e/specs/hu-009-crear-cliente.spec.ts` con un `test()` por Scenario
- [x] 3.2 Gate: ruff, makemigrations, pytest con cobertura, lint, tsc, Vitest, build y la suite e2e completa
- [x] 3.3 Archivar el cambio y fusionar la spec en `openspec/specs/clientes/spec.md`
