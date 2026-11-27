# HU-020 — Control de acceso por rol

## Why

HU-002 dejó una matriz **provisional** de secciones por rol (`apps/usuarios/permisos.py`) y cada
endpoint de escritura repite `requiere_rol(ADMIN)`. Con cuentas reales (HU-019) hace falta la
matriz definitiva de qué puede hacer cada perfil, declarada en un solo lugar, verificada en el
backend, con los intentos denegados auditados y con los valores de comisión ocultos para quien no
puede verlos.

## What Changes

- **Matriz definitiva módulo × acción** (`apps/usuarios/permisos.py`): cada acción
  `"<modulo>.<accion>"` (p. ej. `polizas.crear`, `comisiones.ver`) declara qué perfiles la tienen
  y con qué alcance (`todas` o `propias`). Reemplaza la matriz provisional; las secciones del menú
  (`permisos` de `/me`) se derivan de las acciones `<seccion>.ver`.
- **`requiere_permiso("modulo.accion")`** en `apps/core/permisos.py` (decorador) y
  `verificar_permiso(usuario, accion, propietario_id=None)` (servicios). Una denegación responde
  `403 sin_permiso` y **queda registrada en `Bitacora`** con la acción nueva `acceso_denegado`
  (RN-3).
- **`GET /api/auth/me`** (y el usuario de `POST /api/auth/login`) añade `acciones: [...]`, la lista
  de acciones del rol. `permisos` (secciones) se conserva.
- **Routers migrados** de `requiere_rol` a `requiere_permiso`: aseguradoras, ramos, sedes,
  parámetros y usuarios, incluidas las lecturas (`<modulo>.ver`).
- **Comisiones (RN-2)**: `GET /api/ramos` devuelve `pct` y `gastos_defecto` de cada comisión como
  `null` para los perfiles sin `comisiones.ver`.
- **Frontend**: helper `puede(acciones, accion)` y hook `usePuede()`; se ocultan "Crear póliza",
  "Crear cliente", "Editar"/"Renovar" póliza y los valores de comisión según el perfil;
  `RutaConPermiso` acepta una `accion` para las rutas de alta (`/polizas/nueva`,
  `/clientes/nuevo`). El mensaje de denegación pasa a "No tienes permiso para esta sección."

## Capabilities

### New Capabilities
- `control-acceso`: matriz de permisos por perfil, validación en el backend, auditoría de
  denegaciones y ocultamiento de comisiones.

### Modified Capabilities
- `navegacion`: `/me` entrega también `acciones`; el mensaje de ruta sin permiso es
  "No tienes permiso para esta sección".

## Impact

**Código nuevo**
- `api/apps/core/migrations/0002_*` (opción `acceso_denegado` de `Bitacora.Accion`).
- Pruebas: `apps/usuarios/tests/test_matriz_permisos.py`, `apps/core/tests/test_requiere_permiso.py`,
  `tests/test_permisos_endpoints.py` (tabla endpoint × rol).
- `app/src/components/auth/permisos.ts` (+ prueba), `e2e/specs/hu-020-roles-permisos.spec.ts`.

**Código modificado**
- `api/apps/usuarios/permisos.py`, `schemas.py` (`acciones`); `apps/core/permisos.py`,
  `models.py` (acción de bitácora); `apps/catalogos/api.py`, `schemas.py`; `apps/sedes/api.py`;
  `apps/parametros/api.py`; `apps/usuarios/api_gestion.py`.
- `app/src/api/sesion.ts`, `api/ramos.ts`, `components/auth/RutaConPermiso.tsx`,
  `SinPermiso.tsx`, `App.tsx` (rutas de alta con acción), `pages/DashboardPage.tsx`,
  `pages/polizas/PolizasListPage.tsx`, `PolizaDetailPage.tsx`, `PolizaCreatePage.tsx`,
  `pages/clientes/ClientesListPage.tsx`, `ClienteDetailPage.tsx`.

**No se toca**
- Roles configurables (los cuatro perfiles son fijos). Alcance por sede.
