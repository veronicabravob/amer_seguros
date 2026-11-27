## 1. Backend

- [x] 1.1 Implementar `services.obtener_detalle`, `beneficiario_aplica`, `contadores`, `puede_editar` y `exigir_edicion` (D1, D3–D5, D8); verificar con pruebas del armado del detalle, la regla del beneficiario oneroso, los contadores, las comisiones por perfil y la edición sólo de las propias
- [x] 1.2 Exponer `GET /api/polizas/{id}` y `GET /api/polizas/{id}/actividad`; verificar el contrato (200, 401, 404 por inexistente y por otra sede)

## 2. Frontend

- [x] 2.1 Ampliar `app/src/api/polizas.ts` con el detalle y la actividad, y `Tabs` con `testId`
- [x] 2.2 Reescribir `PolizaDetailPage.tsx` sobre el API (D9) y retirar `buildPolicyDetail`; verificar con Vitest resumen, valores, comisión oculta, tomador y asegurado, "No aplica", pestañas, volver con filtros y póliza inexistente

## 3. Cierre

- [x] 3.1 Escribir `e2e/specs/hu-013-detalle-poliza.spec.ts` con un `test()` por Scenario y verificar en HU-020 CA-2 la edición limitada con pólizas reales
- [ ] 3.2 Gate: ruff, makemigrations, pytest con cobertura, lint, tsc, Vitest, build, `openspec validate --strict` y la suite e2e completa
- [ ] 3.3 Archivar el cambio y fusionar la spec en `openspec/specs/polizas/spec.md`
