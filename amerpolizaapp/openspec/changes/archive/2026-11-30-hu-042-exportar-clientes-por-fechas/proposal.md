# HU-042 (ampliación) — Exportar clientes por rango de fecha de alta

## Why

Al responder las preguntas abiertas de HU-042 (30-nov), AMER pidió el mismo rango de fechas
«Desde / Hasta» en la exportación del listado de clientes. También confirmó que no tiene
plantillas atadas a «Prima anual (IVA incluido)», así que el renombre a «Prima con IVA» queda.

## What Changes

- El diálogo de exportar del listado de clientes ofrece «Desde» y «Hasta» (opcionales) por la
  **fecha de alta** del cliente, combinados con los filtros del listado (búsqueda, estado, tipo,
  ciudad). Mismas reglas que en pólizas: 422 en `desde` si es posterior al `hasta`, aviso sin
  registros, la selección ignora el rango y la auditoría lo guarda.
- La exportación de clientes agrega la columna «Fecha de alta» al final.
- Nombre del archivo con el rango: `clientes-alta-2026-11-01-a-2026-11-30.xlsx` (o `-desde-`,
  `-hasta-`).

## Capabilities

### New Capabilities

_(ninguna)_

### Modified Capabilities

- `exportaciones`: los clientes también se exportan por rango de fechas (fecha de alta), con la
  columna «Fecha de alta» y el nombre del archivo con el rango.

## Impact

- `api/apps/exportaciones`: `api.py` (`desde`, `hasta`, `fecha` en los filtros de clientes),
  `services.py` (fechas por módulo, rango sobre clientes, fecha de alta en las filas),
  `columnas.py` («Fecha de alta»). Sin migraciones.
- `app/src/api/exportar.ts` (fechas por módulo), `DialogoExportar.tsx` y `ClientesListPage.tsx`.
- `e2e/specs/hu-025-exportar.spec.ts`: el encabezado de clientes ahora termina en «Fecha de alta».
