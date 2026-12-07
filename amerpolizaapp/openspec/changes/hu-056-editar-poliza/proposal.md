# HU-056 — Editar una póliza emitida

## Why

AMER reportó el 06-dic que no puede corregir una póliza mal emitida («me confundí de vendedor y no
me deja editarlo»). El botón «Editar» del detalle existe para quien tiene `polizas.editar`, pero no
hace nada: después de emitir sólo se pueden cambiar las observaciones (HU-044) y la periodicidad
(HU-033).

## What Changes

- `GET /api/polizas/{id}/edicion`: los valores editables (con la prima **inicial**, HU-054), las
  opciones (aseguradoras, ramos, vendedores asignables) y los bloqueos vigentes.
- `PATCH /api/polizas/{id}`: edita sólo los campos enviados con las mismas validaciones de la
  emisión (422 por campo, 409 `numero_duplicado` en la misma aseguradora), re-liquida en el backend
  la prima inicial y le suma los anexos, vuelve a congelar la comisión del vendedor (el nuevo, o el
  mismo con su % congelado), mueve la sede y la cuenta dueña con el vendedor y regenera las cuotas
  sin abonos; lo pagado no se toca.
- Bloqueos con 409: póliza Cancelada (sólo datos, no valores, fechas, periodicidad, aseguradora ni
  ramo), póliza Renovada (no fechas), aseguradora con giros o comisiones cobradas, vigencia que deja
  anexos o riesgos por fuera.
- El historial registra cada edición como «Edición» con cada campo «antes → después».
- Pantalla «Editar póliza» (`/polizas/:id/editar`) desde el botón «Editar» del detalle.

## Capabilities

### New Capabilities

- `edicion-polizas`: corregir una póliza emitida, sus efectos en dinero, cuotas y comisión, sus
  bloqueos y su rastro en el historial.

### Modified Capabilities

(ninguna: la emisión, la liquidación y las cuotas no cambian; la edición las reutiliza)

## Impact

- Backend: `apps/polizas/edicion.py` (nuevo), `api.py`, `schemas.py`; `apps/comisiones/services.py`
  (recalcular la comisión congelada del vendedor). Sin migraciones.
- Frontend: `pages/polizas/PolizaEditPage.tsx` (nuevo), `pages/polizas/BuscadorCliente.tsx`
  (nuevo), `api/edicion.ts` (nuevo), ruta en `App.tsx`, botón del detalle, etiquetas del historial.
- E2E: `hu-056-editar-poliza.spec.ts`.
