## 1. Backend

- [x] 1.1 Implementar `editar_cliente` con las reglas del alta, el bloqueo del documento con pólizas emitidas (D1) y la auditoría campo a campo (D3); verificar con pruebas de cambios, sin cambios, documento repetido y documento con pólizas
- [x] 1.2 Implementar `cambiar_estado_cliente` con `TRANSICIONES` y el bloqueo por pólizas vigentes (D2); verificar con pruebas de las transiciones válidas e inválidas, el mensaje con el número y los seleccionables
- [x] 1.3 Exponer `PUT /api/clientes/{id}` y `PATCH /api/clientes/{id}/estado` con sus roles; verificar con pruebas de contrato (200, 403, 404, 409, 422)

## 2. Frontend

- [x] 2.1 Agregar `editarCliente`, `cambiarEstadoCliente` y `ACCION_DE_ESTADO` a `app/src/api/clientes.ts`
- [x] 2.2 Modo edición de `ClienteFormPage.tsx` en `/clientes/:id/editar` y botones de edición y estado en la ficha (D4); verificar con Vitest

## 3. Cierre

- [x] 3.1 Escribir `e2e/specs/hu-011-editar-cliente.spec.ts` con un `test()` por Scenario
- [x] 3.2 Gate: ruff, makemigrations, pytest con cobertura, lint, tsc, Vitest, build y la suite e2e completa
- [x] 3.3 Archivar el cambio y fusionar la spec en `openspec/specs/clientes/spec.md`
