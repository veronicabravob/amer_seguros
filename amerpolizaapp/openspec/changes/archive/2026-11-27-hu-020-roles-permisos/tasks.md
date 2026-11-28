## 1. Matriz y verificación (backend)

- [x] 1.1 Matriz definitiva módulo × acción en `apps/usuarios/permisos.py` (D1, D3); verificar con pruebas parametrizadas rol × acción y de secciones derivadas
- [x] 1.2 `requiere_permiso` y `verificar_permiso` con alcance `propias` (D2) y auditoría `acceso_denegado` (D4) en `apps/core/permisos.py`; verificar con pruebas unitarias y `makemigrations --check`
- [x] 1.3 `/api/auth/me` y login con `acciones`; verificar con pruebas de HU-001/HU-002

## 2. Routers

- [x] 2.1 Aseguradoras, ramos, sedes, parámetros y usuarios con `requiere_permiso`; verificar con la tabla endpoint × rol
- [x] 2.2 Comisiones de ramos en `null` sin `comisiones.ver` (D5); verificar con pruebas de contrato

## 3. Frontend

- [x] 3.1 `acciones` en la sesión, `puede`/`usePuede`, `RutaConPermiso` con `accion`; verificar con Vitest
- [x] 3.2 Ocultar botones de pólizas y clientes y los valores de comisión según el perfil; verificar con Vitest

## 4. Cierre

- [x] 4.1 `e2e/specs/hu-020-roles-permisos.spec.ts` con un `test()` por Scenario
- [x] 4.2 Gate completo
- [x] 4.3 Archivar el cambio y fusionar las specs
