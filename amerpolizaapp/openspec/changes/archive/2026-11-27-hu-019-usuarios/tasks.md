## 1. Modelo y migraciones

- [x] 1.1 Añadir `nombre_usuario`, `telefono`, `nombre_normalizado` y la FK `sede` a `Usuario` con las migraciones `0003`–`0005` (D4); verificar con pruebas de la migración de datos y `makemigrations --check`
- [x] 1.2 Ajustar `seed.py` de usuarios (sede por FK, `nombre_usuario`) y la fixture `crear_usuario`; verificar con las pruebas de semilla

## 2. Sedes sobre la relación

- [x] 2.1 Conteo y borrado protegido de sedes por la FK; quitar la propagación del renombre; verificar con las pruebas de `apps/sedes`

## 3. Gestión de usuarios (backend)

- [x] 3.1 Validador `LetrasYNumerosValidator` y política completa (D3); verificar con pruebas de longitud, letras/números y contraseña común
- [x] 3.2 Servicios `listar`, `crear`, `editar`, `cambiar_estado` con unicidad, confirmación, último administrador (D5), revocación de sesiones (D6) y bitácora (D7); verificar con pruebas unitarias
- [x] 3.3 Router `/api/usuarios` sólo para Administrador, montado en `config/api.py`; verificar con pruebas de contrato (200, 201, 403, 404, 409, 422) y que ninguna respuesta trae la contraseña
- [x] 3.4 `/api/auth/me` mantiene `sede` como texto; verificar con las pruebas de HU-001/HU-002

## 4. Frontend

- [x] 4.1 `app/src/api/usuarios.ts`; verificar con `tsc -b` y pruebas de Vitest
- [x] 4.2 `UsuariosListPage.tsx` con buscador y filtro por perfil desde el API; verificar con Vitest
- [x] 4.3 `UsuarioFormPage.tsx` con alta, edición, errores por campo y activar/desactivar; verificar con Vitest

## 5. Cierre

- [x] 5.1 `e2e/specs/hu-019-usuarios.spec.ts` con un `test()` por Scenario
- [x] 5.2 Gate completo
- [x] 5.3 Archivar el cambio y fusionar las specs
