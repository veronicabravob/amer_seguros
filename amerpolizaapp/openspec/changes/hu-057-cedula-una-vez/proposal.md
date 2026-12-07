# HU-057 — La cédula del cliente se pide una sola vez

## Why

AMER reportó el 06-dic que el asistente pide la cédula en cada póliza nueva de un cliente que ya la
entregó. Con HU-032 la cédula sólo contaba si estaba en la ficha del cliente, y la que se carga con
una póliza quedaba sólo en esa póliza: el cliente nunca «la tenía» y el indicador «Documentos
pendientes» la seguía mostrando en sus otras pólizas.

## What Changes

- La cédula del tomador cuenta como entregada si hay una no eliminada en su ficha **o** en
  cualquiera de sus pólizas (como tomador): en lo que pide la emisión y la renovación, en lo que
  valida el servidor y en «Documentos pendientes» (detalle, fila del listado y filtro).
- `GET /api/polizas/documentos-requeridos`: `origen` admite `otra_poliza`; el paso 4 muestra «Ya
  está en otra póliza del cliente».
- La cédula que se carga con una póliza (asistente o pestaña Archivos) se copia también a la ficha
  del tomador si ésta no tiene cédula.
- Comando `copiar_cedulas_a_ficha` (simula por omisión; `--aplicar`) para completar las fichas de
  los clientes existentes.

## Capabilities

### New Capabilities

(ninguna)

### Modified Capabilities

- `documentos-obligatorios`: la cédula del tomador se reutiliza entre pólizas y se copia a la ficha.

## Impact

- Backend: `apps/polizas/documentos.py`, `apps/polizas/archivos.py`, `apps/polizas/schemas.py`,
  comando `apps/polizas/management/commands/copiar_cedulas_a_ficha.py`. Sin migraciones.
- Frontend: `api/documentos.ts`, `pages/polizas/DocumentosObligatorios.tsx` (un texto).
- E2E: `hu-057-cedula-una-vez.spec.ts`.
