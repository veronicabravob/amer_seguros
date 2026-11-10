## 1. Modelos

- [ ] 1.1 `Ramo` y `ComisionRamo` (D2) con su migración; verificar con pruebas de la restricción única sin distinguir mayúsculas, rango de comisión y gastos negativos, y `makemigrations --check`

## 2. Servicios

- [ ] 2.1 `crear_ramo` / `actualizar_ramo` con unicidad (`ramo_duplicado`), comisiones (repetida, inexistente, inactiva, reemplazo) y bitácora; verificar con pruebas de CA-1, CA-2 y CA-3
- [ ] 2.2 `listar_ramos(q, activo)` con búsqueda por subramo, ramo principal o aseguradora, sin duplicar filas; verificar con pruebas de CA-5
- [ ] 2.3 `comision_aplicable(ramo, aseguradora)`; verificar con pruebas de pareja asociada, no asociada y dos aseguradoras con porcentajes distintos (CA-2)
- [ ] 2.4 `cambiar_estado_ramo` y `eliminar_ramo` con el punto de extensión `contar_polizas_del_ramo`; verificar con monkeypatch la regla RN-3
- [ ] 2.5 Conteo real de ramos en el listado de aseguradoras (D9); verificar con una prueba

## 3. API

- [ ] 3.1 Esquemas y `ramos_router` montado en `/api/ramos`; verificar con pruebas de contrato (201, 200, 204, 404, 409, 422, 401 y 403)

## 4. Semilla

- [ ] 4.1 Ramos del prototipo en `apps/catalogos/seed.py`; verificar idempotencia y el "+N" de cada ramo

## 5. Frontend

- [ ] 5.1 `app/src/api/ramos.ts` (`fechaCorta` incluida); verificar con Vitest
- [ ] 5.2 Conectar `RamosListPage.tsx` y `RamoFormPage.tsx` (D10, D11); verificar con Vitest los obligatorios sin petición, las filas de comisión y el envío

## 6. Pruebas y cierre

- [ ] 6.1 `e2e/specs/hu-005-ramos.spec.ts`, un `test()` por `#### Scenario`
- [ ] 6.2 Gate completo (backend, frontend y suite E2E entera)
- [ ] 6.3 `openspec validate hu-005-ramos` y archivo del cambio
