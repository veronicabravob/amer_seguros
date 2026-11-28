# HU-024 — Selección múltiple y acciones masivas

## Why

Cuando vencen veinte pólizas el mismo mes, gestionarlas una por una es el cuello de botella de la
operación. Los listados de pólizas y de clientes ya dibujan las casillas y la barra de acciones del
prototipo, pero la selección no tiene reglas (qué pasa al cambiar de página o de filtro) y los
botones de la barra no hacen nada. Este cambio define qué significa seleccionar, cómo se confirma
una acción sobre la selección, cómo se informa un resultado parcial y cómo queda auditado el lote.

## What Changes

- Selección por fila y desde el encabezado (todos los registros de la página del filtro actual),
  con el mismo conteo en la barra de acciones y en el encabezado de la pantalla.
- "Limpiar" vacía la selección y oculta la barra; la casilla de la fila no abre el detalle.
- Cambiar de filtro o de página con registros seleccionados pide confirmación antes de perder la
  selección (RN-1).
- Motor de acciones masivas en el backend (`apps/core/lotes.py`): un registro de acciones por
  módulo, una sola petición por lote, resultado por identificador, cada registro en su propio
  punto de guardado y un evento de bitácora por lote (RN-3).
- Endpoints `POST /api/polizas/acciones-masivas` y `POST /api/clientes/acciones-masivas`
  (`{accion, ids}` → resultado por id); el permiso de cada acción se valida en el backend (RN-2).
- Componentes de la interfaz: barra de acciones, confirmación con el número de registros
  afectados (CA-4), informe de resultado parcial con el motivo de cada fallo (CA-5) y aviso de
  pérdida de la selección.
- Los botones de la barra que no tenían comportamiento (Enviar email, Exportar y Segmentar en
  clientes) se retiran: Exportar vuelve con HU-025 y el envío de avisos con HU-026.

## Capabilities

### New Capabilities
- `acciones-masivas`: selección múltiple en los listados y ejecución de acciones por lote.

### Modified Capabilities
<!-- Ninguna. -->

## Impact

**Código nuevo / modificado**
- `api/apps/core/lotes.py`, `api/apps/core/schemas.py`, `api/apps/core/models.py` (acción de
  bitácora `accion_masiva` y su migración), `api/apps/polizas/api.py`, `api/apps/clientes/api.py`.
- `app/src/data/seleccion.ts`, `app/src/api/lotes.ts`, `app/src/components/seleccion/`,
  `PolizasListPage.tsx`, `ClientesListPage.tsx` y sus pruebas.
- `e2e/specs/hu-024-acciones-masivas.spec.ts`.

**No se toca**
- La renovación (HU-016, E6): queda un punto de extensión documentado en `apps/core/lotes.py`.
- La exportación (HU-025) y el envío de avisos (HU-026), que se registran como acciones después.
- La emisión, la liquidación y los vendedores (E6).
