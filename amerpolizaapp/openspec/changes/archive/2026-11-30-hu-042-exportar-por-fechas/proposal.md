# HU-042 — Exportar pólizas por rango de fechas con primas sin IVA y ramo principal

## Why

AMER saca las cifras del mes desde la exportación del listado de pólizas, pero hoy no puede acotar
por fechas (p. ej. del 01/11/2026 al 30/11/2026) y el archivo sólo trae la prima con IVA. Para lo
interno la agencia maneja la prima neta antes de IVA y necesita también el ramo principal (la
línea) para agrupar. Pedido del documento de comentarios del 30-nov: «que en la opción de exportar
nos deje exportar por fecha», «que se baje la prima neta antes de IVA… si se puede dejar la prima
neta y prima con IVA también» y «que se deje también descargar el ramo principal».

## What Changes

- **Rango de fechas en la exportación de pólizas**: el diálogo de exportar del listado ofrece
  «Desde» y «Hasta» (opcionales; uno solo deja el rango abierto) y a qué fecha aplican: fecha de
  expedición (por omisión, la producción del mes) o inicio de vigencia. Se combina con los
  filtros activos del listado. `desde > hasta` es entrada inválida (422 en `desde`) y el diálogo
  no deja descargar.
- **Columnas de cifras** en la exportación de pólizas: «Ramo principal», «Fecha de expedición»,
  «Prima neta (antes de IVA)», «Gastos de expedición», «IVA» (de la prima), «Prima con IVA» y
  «Total a pagar». La columna «Prima anual (IVA incluido)» pasa a llamarse «Prima con IVA» (mismo
  valor) para no duplicarla. Las de comisión siguen sólo con `comisiones.ver`, al final.
- **Nombre del archivo con el rango**: `polizas-expedidas-2026-11-01-a-2026-11-30.xlsx` (o
  `polizas-inicio-…`, `…-desde-…`, `…-hasta-…`). Sin rango sigue `polizas-<hoy>.xlsx`.
- La auditoría guarda el rango con los filtros.

## Capabilities

### New Capabilities

_(ninguna)_

### Modified Capabilities

- `exportaciones`: el listado de pólizas se exporta por rango de fechas, con columnas de cifras
  (ramo principal, prima neta, IVA, prima con IVA) y el nombre del archivo indica el rango.

## Impact

- `api/apps/exportaciones`: `api.py` (filtros `desde`, `hasta`, `fecha`), `services.py` (rango,
  validación, nombre), `columnas.py` (columnas de cifras). Sin migraciones.
- `app/src/components/seleccion/DialogoExportar.tsx`, `app/src/api/exportar.ts`,
  `app/src/data/seleccion.ts` (texto del alcance) y `PolizasListPage.tsx` (habilita el rango).
- El listado en pantalla no cambia.
