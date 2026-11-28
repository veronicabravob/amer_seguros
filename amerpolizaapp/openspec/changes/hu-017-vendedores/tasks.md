## 1. Modelo y migraciones

- [ ] 1.1 App `apps/comisiones` con `Vendedor` y `ComisionAnualVendedor` (D2) y migración; verificar con pruebas del modelo y `makemigrations --check`
- [ ] 1.2 `Poliza.vendedor` (FK) con su migración; verificar con `makemigrations --check`

## 2. Backend

- [ ] 2.1 Servicios: validación por tipo de persona (D3), unicidad, por año (D5), estado (D6), búsqueda y bitácora; verificar con pruebas unitarias
- [ ] 2.2 Permisos `vendedores.ver` / `vendedores.gestionar` y router `/api/vendedores` (D7); verificar con pruebas de contrato (200, 201, 403, 404, 409, 422)
- [ ] 2.3 Emisión con `vendedor_id` y `GET /api/polizas/vendedores` (D1); verificar con las pruebas de emisión
- [ ] 2.4 Semilla de vendedores y orden de `seed` (D8); verificar con las pruebas de semilla

## 3. Frontend

- [ ] 3.1 `app/src/api/vendedores.ts`; verificar con Vitest
- [ ] 3.2 `VendedoresListPage.tsx` con pestañas, buscador y datos del API; verificar con Vitest
- [ ] 3.3 `VendedorFormPage.tsx` con alta, edición, NIT, agencia y porcentajes por año; verificar con Vitest
- [ ] 3.4 Paso 4 del asistente con vendedores; verificar con Vitest

## 4. Cierre

- [ ] 4.1 `e2e/specs/hu-017-vendedores.spec.ts` con un `test()` por Scenario y e2e de HU-014 al día
- [ ] 4.2 Gate completo
- [ ] 4.3 Archivar el cambio y fusionar las specs
