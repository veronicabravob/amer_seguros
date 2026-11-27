# HU-019 — Gestionar usuarios de la agencia

## Why

HU-001 dio la sesión, pero las cuentas sólo se crean a mano en la base de datos: no hay forma de
sumar gente al sistema ni de retirarla, y HU-020 no tiene sobre qué operar. Además `Usuario.sede`
es todavía texto libre, así que el conteo de usuarios de HU-007 se calcula comparando nombres y un
renombre de sede obliga a reescribir usuarios. `config/UsuariosListPage.tsx` y
`config/UsuarioFormPage.tsx` ya tienen la pantalla, pero sobre `mockData.ts`.

## What Changes

- **`Usuario.sede` pasa a llave foránea** a `apps.sedes.Sede` (con migración de datos que asigna
  por nombre, sin distinguir mayúsculas ni acentos). `GET /api/auth/me` sigue devolviendo `sede`
  como el **nombre** de la sede (texto), para no romper el frontend de HU-001/HU-002.
- **Campos nuevos** en `Usuario`: `nombre_usuario` (único, identificador visible), `telefono`
  (celular, opcional) y `nombre_normalizado` (derivado, para la búsqueda sin acentos).
- **Endpoints** `GET/POST /api/usuarios`, `GET/PUT /api/usuarios/{id}` y
  `PATCH /api/usuarios/{id}/estado`, sólo para el Administrador.
- **Política de contraseña** (RN-2): los validadores de HU-001 (mínimo 8, contraseña común) más
  letras y números; la contraseña nunca sale en una respuesta. Confirmación obligatoria al crear.
- **Unicidad** de correo y nombre de usuario con error que dice cuál está repetido.
- **Regla del último administrador activo**: no se puede desactivar ni cambiar de perfil.
- **Desactivar** una cuenta revoca sus sesiones vivas y conserva su historial y atribución.
- **HU-007 sobre la llave foránea**: el conteo de usuarios y el borrado protegido de sedes usan la
  relación; desaparece la sincronización por nombre al renombrar una sede.
- **Pantallas** `UsuariosListPage.tsx` (buscador, filtro por perfil) y `UsuarioFormPage.tsx` (alta
  y edición) conectadas al API (`app/src/api/usuarios.ts`).

## Capabilities

### New Capabilities
- `usuarios`: alta, edición, listado, filtro por perfil, activación y desactivación de las cuentas
  del equipo, con política de contraseña, unicidad y protección del último administrador.

### Modified Capabilities
- `autenticacion`: la cuenta inactiva incluye las desactivadas desde la gestión de usuarios, y la
  desactivación cierra las sesiones vivas.

## Impact

**Código nuevo**
- `api/apps/usuarios/` → `gestion.py` (servicios de gestión), `api_gestion.py` (router
  `/api/usuarios`), `validadores.py`, migraciones `0003`–`0005`, pruebas.
- `app/src/api/usuarios.ts` y pruebas de Vitest de las dos pantallas.
- `e2e/specs/hu-019-usuarios.spec.ts`.

**Código modificado**
- `api/apps/usuarios/models.py`, `schemas.py` (`sede` como nombre), `seed.py` (sede por FK y
  `nombre_usuario`), `auth.py` (`select_related` de la sede).
- `api/apps/sedes/services.py` y `seed.py`: conteo y borrado por la relación.
- `api/config/api.py`: monta `/usuarios` (una línea). `api/config/settings/base.py`: un validador
  más en `AUTH_PASSWORD_VALIDATORS`.
- `api/conftest.py`: `crear_usuario(sede="Tunja")` resuelve la sede por nombre si existe.
- `app/src/pages/config/UsuariosListPage.tsx`, `UsuarioFormPage.tsx`. La edición usa
  `/configuracion/usuarios/nuevo?id=N` (como aseguradoras y ramos): `App.tsx` no cambia.
- `e2e/specs/hu-007-sedes.spec.ts`: las cuentas de prueba se asignan a la sede por la relación.

**No se toca**
- Los permisos por perfil (HU-020): aquí sólo se asigna el perfil.
