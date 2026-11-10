# HU-002 — Estructura de navegación

## Why

El prototipo ya tiene `AppShell` con barra lateral y superior, pero el menú está escrito en el
código igual para todos, la barra superior no dice de qué agencia es la aplicación y nada impide
que un rol sin acceso a Configuración entre por la ruta directa. Este cambio convierte la
navegación en comportamiento especificado y verificable (sección activa, redirecciones por
defecto, identidad real y menú según permisos) antes de que las épicas siguientes cuelguen sus
pantallas de él.

## What Changes

- **Sección activa**: el ítem del menú queda resaltado también en las rutas hijas
  (`/polizas/PZ001` resalta "Pólizas").
- **Redirecciones**: con sesión, `/` y cualquier ruta desconocida llevan a `/dashboard` (sin
  sesión siguen llevando a `/login`, como fija HU-001).
- **Identidad**: el pie de la barra lateral muestra nombre y rol del usuario autenticado y la barra
  superior muestra el nombre de la agencia, ambos tomados de `GET /api/auth/me`.
- **Menú según permisos**: el menú se arma con la lista `permisos` del usuario; una sección sin
  permiso no aparece y su ruta directa muestra "No tienes permiso" dentro del marco de la
  aplicación.
- **API** — `GET /api/auth/me` y la respuesta de `POST /api/auth/login` (`{"usuario": {...}}`)
  añaden dos campos al usuario: `permisos: string[]` (secciones visibles) y `agencia: string`.
  Es un cambio aditivo: ningún campo existente cambia.
- **Matriz de permisos provisional** en el backend (`Administrador` ve todo; los demás roles, todo
  menos `configuracion`) hasta que HU-020 defina la definitiva.

## Capabilities

### New Capabilities
- `navegacion`: estructura de navegación de la aplicación autenticada — sección activa,
  redirecciones por defecto, identidad del usuario y de la agencia en el marco, y menú y acceso a
  secciones según los permisos del rol.

### Modified Capabilities
<!-- Ninguna: `autenticacion` no cambia sus requisitos; `/api/auth/me` sólo gana campos. -->

## Impact

**Backend (`api/`)**
- `apps/usuarios/permisos.py` (nuevo): secciones y matriz provisional rol → secciones.
- `apps/usuarios/schemas.py`: `UsuarioOut` con `permisos` y `agencia`.
- `config/settings/base.py`: `AGENCIA_NOMBRE = "AMER Seguros"`.

**Frontend (`app/`)**
- `src/api/sesion.ts`: tipo `UsuarioSesion` con `permisos` y `agencia`.
- `src/components/layout/menu.ts` (nuevo): definición del menú y cálculo puro de ítems visibles.
- `src/components/layout/Sidebar.tsx`, `Topbar.tsx`: menú por permisos, agencia en la barra.
- `src/components/auth/RutaConPermiso.tsx` (nuevo) y `SinPermiso`: pantalla "No tienes permiso".
- `src/App.tsx`: cada sección detrás de su permiso.

**Pruebas**: pytest de la matriz y del contrato de `/me`; Vitest del cálculo del menú, del
`Sidebar`, del `Topbar` y de la ruta con permiso; E2E `e2e/specs/hu-002-navegacion.spec.ts`.

**Dependencias**: ninguna nueva.
