## 1. Backend

- [x] 1.1 `Poliza.motivo_no_renovacion` y migración (D3); verificar con `makemigrations --check`
- [x] 1.2 `renovacion.py`: disponibilidad (D4), vigencia siguiente con fin de mes y bisiestos (D5), propuesta y renovación por `emision.crear_poliza` con origen (D6); verificar con pytest
- [x] 1.3 Detalle con `renovacion`, `poliza_origen` y `renovaciones` (D4, D7); endpoints `GET /renovacion` y `POST /renovar`; verificar el contrato (200, 201, 403, 404, 409, 422)

## 2. Frontend

- [x] 2.1 Acción "Renovar" y motivo en el detalle; cadena con enlaces; verificar con Vitest
- [x] 2.2 Asistente en modo renovación (`/polizas/:id/renovar`); verificar con Vitest

## 3. Cierre

- [x] 3.1 `e2e/specs/hu-016-renovar-poliza.spec.ts` con un `test()` por Scenario
- [x] 3.2 Gate completo
- [x] 3.3 Archivar el cambio y fusionar las specs
