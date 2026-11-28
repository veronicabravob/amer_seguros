## 1. Backend

- [ ] 1.1 Modelo `Anexo` y migración (D1); verificar con `makemigrations --check`
- [ ] 1.2 `anexos.py`: disponibilidad (D4), fecha (D5), motivo, consecutivo (D3) y nueva liquidación (D6); verificar con pytest
- [ ] 1.3 Contador real de anexos, `anexos` en el detalle, contador de uso del motivo; endpoints `GET/POST /api/polizas/{id}/anexos` (D9) e inventario de permisos

## 2. Frontend

- [ ] 2.1 `api/expediente.ts` y pestaña "Anexos" con tabla, modal de alta y botón deshabilitado con motivo; verificar con Vitest

## 3. Cierre

- [ ] 3.1 `e2e/specs/hu-027-anexos.spec.ts` con un `test()` por Scenario
- [ ] 3.2 Gate completo
- [ ] 3.3 Archivar el cambio y fusionar las specs
