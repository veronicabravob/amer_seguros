# HU-011 — Editar cliente y cambiar su estado

## Why

Los datos de contacto cambian y los clientes dejan de serlo; sin edición ni ciclo de estado la
base envejece. La ficha (HU-010) ya muestra los datos y la actividad, pero no hay cómo
corregirlos ni cómo inactivar a un cliente. Este cambio agrega la edición (reutilizando el
formulario de HU-009), el ciclo de estado con sus restricciones y la auditoría campo a campo que
se ve en la actividad del cliente.

## What Changes

- **Endpoints** `PUT /api/clientes/{id}` (editar, mismas reglas del alta) y
  `PATCH /api/clientes/{id}/estado` (Prospecto→Cliente, Cliente→Inactivo, Inactivo→Cliente).
- **Bloqueos**: el documento no cambia si el cliente tiene pólizas emitidas (CA-2) y no se
  inactiva un cliente con pólizas vigentes, informando cuántas (CA-4). Ambos conteos son puntos
  de extensión (`contar_polizas_emitidas`, `contar_polizas_vigentes`) que hoy devuelven 0.
- **Auditoría** (RN-2): cada edición con cambios y cada cambio de estado deja en la bitácora
  autor, fecha y `{"cambios": {campo: {"antes", "despues"}}}`; la ficha lo muestra en la
  actividad.
- **Pantalla**: `ClienteFormPage.tsx` en modo edición (`/clientes/{id}/editar`) y, en la ficha,
  los botones "Editar" y de cambio de estado con confirmación (`Modal`).

## Capabilities

### New Capabilities
<!-- Ninguna. -->

### Modified Capabilities
- `clientes`: edición del cliente, ciclo de estados con bloqueos y trazabilidad de los cambios.

## Impact

**Código nuevo**
- `api/apps/clientes/tests/test_edicion.py`, `e2e/specs/hu-011-editar-cliente.spec.ts`.

**Código modificado**
- `api/apps/clientes/{services,api}.py`.
- `app/src/api/clientes.ts`, `app/src/App.tsx` (ruta `/clientes/:id/editar`),
  `app/src/pages/clientes/ClienteFormPage.tsx`, `app/src/pages/clientes/ClienteDetailPage.tsx`
  y sus pruebas.

**No se toca**
- `apps/core/*`, `apps/usuarios/*`.
