## 1. Backend

- [x] 1.1 Implementar `obtener_cliente`, `polizas_del_cliente` (punto de extensión), `actividad_del_cliente` y `cambiar_preferencias` (D1–D4); verificar con pruebas de la ficha, el borrador, el límite y orden de 10 eventos y la persistencia de las preferencias
- [x] 1.2 Exponer `GET /api/clientes/{id}`, `/polizas`, `/actividad` y `PATCH /notificaciones`; verificar con pruebas de contrato (200, 401, 403, 404, 422)

## 2. Frontend

- [x] 2.1 Ampliar `app/src/api/clientes.ts` con la ficha, las pólizas, la actividad y las preferencias
- [x] 2.2 Reescribir `ClienteDetailPage.tsx` sobre el API (D5); verificar con Vitest el armado de la ficha, el estado vacío, las pólizas, los interruptores y el cliente inexistente

## 3. Cierre

- [x] 3.1 Escribir `e2e/specs/hu-010-detalle-cliente.spec.ts` con un `test()` por Scenario
- [x] 3.2 Gate: ruff, makemigrations, pytest con cobertura, lint, tsc, Vitest, build y la suite e2e completa
- [x] 3.3 Archivar el cambio y fusionar la spec en `openspec/specs/clientes/spec.md`
