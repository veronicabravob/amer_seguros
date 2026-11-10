# HU-007 — Gestionar sedes

## Why

Usuarios (HU-019) y vendedores (HU-017) pertenecen a una sede, y la operación se reporta por
oficina. `app/src/pages/config/SedesPage.tsx` ya muestra la tabla con la etiqueta PRINCIPAL y el
número de usuarios, pero sobre `mockData.ts`: nada se guarda, el conteo es un número escrito a mano
y nada impide tener dos sedes principales. Este cambio introduce la entidad `Sede` en el backend,
su invariante de sede principal única y el conteo calculado de usuarios.

## What Changes

- **App Django nueva `apps/sedes`** con el modelo `Sede` (nombre, correo, teléfono, dirección,
  ciudad, marca de principal), heredando de `ModeloAuditable`.
- **Endpoints** `GET /api/sedes?q=`, `POST /api/sedes`, `PUT /api/sedes/{id}`,
  `PATCH /api/sedes/{id}/principal` y `DELETE /api/sedes/{id}`. Sólo el Administrador escribe;
  cualquier usuario con sesión consulta.
- **Invariante de sede principal única**: la primera sede queda principal automáticamente,
  marcar otra traslada la marca y no se puede dejar al sistema sin principal.
- **Conteo de usuarios calculado** (no capturado) y **borrado protegido**: una sede con usuarios
  no se elimina y el mensaje dice cuántos hay que reasignar.
- **Helper de búsqueda reutilizable** `apps/core/busqueda.py` (sin mayúsculas ni acentos, igual
  en SQLite y PostgreSQL), que también usarán los catálogos de HU-006.
- **Campo "Ciudad"** separado de la dirección, para que el buscador filtre por ciudad (CA-5).
- **Pantalla** `SedesPage.tsx` conectada al API (`app/src/api/sedes.ts`), con edición y borrado.
- **Semilla** `apps/sedes/seed.py` con las tres sedes del prototipo (anonimizadas).

## Capabilities

### New Capabilities
- `sedes`: registro, edición, búsqueda y borrado protegido de las sedes de la agencia, con una
  única sede principal y el conteo calculado de usuarios asignados.

### Modified Capabilities
<!-- Ninguna. -->

## Impact

**Código nuevo**
- `api/apps/sedes/` (`models.py`, `schemas.py`, `services.py`, `api.py`, `seed.py`, `tests/`,
  migración inicial).
- `api/apps/core/busqueda.py` y su prueba.
- `app/src/api/sedes.ts`, `app/src/pages/config/SedesPage.test.tsx`.
- `e2e/specs/hu-007-sedes.spec.ts`.

**Código modificado (cambios mínimos y aditivos en archivos compartidos)**
- `api/config/api.py`: monta el router en `/sedes`.
- `api/config/settings/base.py`: `apps.sedes` en `INSTALLED_APPS`.
- `api/apps/core/management/commands/seed.py`: `"sedes"` antes de `"usuarios"` en `ORDEN_APPS`.
- `app/src/pages/config/SedesPage.tsx`: datos del API en lugar del mock.

**No se toca**
- `apps/usuarios` (el modelo `Usuario` sigue con `sede` en texto; ver design D3).
