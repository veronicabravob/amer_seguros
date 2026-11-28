# HU-030 — Siniestros e historial de la póliza

## Why

El siniestro es el momento en que el cliente mide si valió la pena contratar, y el historial es lo
que permite responder una auditoría sin reconstruir la verdad de memoria. Este cambio cierra el
expediente de la póliza.

## What Changes

- **Modelos** `Siniestro` (consecutivo por póliza, fecha de ocurrencia, descripción, valor
  reclamado, estado del catálogo) y `CambioEstadoSiniestro` (traza inmutable con autor y fecha).
- **Reglas**: estado inicial "Solicitado"; transiciones libres entre estados activos; advertencia y
  confirmación explícita cuando la ocurrencia queda fuera de la vigencia.
- **Historial** consolidado desde la bitácora de eventos (una sola fuente, append-only) y la cadena
  de renovaciones; `Bitacora` deja de poder actualizarse o borrarse por instancia.
- **Endpoints** `GET/POST /api/polizas/{id}/siniestros`, `PATCH /api/siniestros/{id}/estado`,
  `GET /api/polizas/{id}/historial`.
- **Detalle**: pestañas "Siniestros" (tabla, alta, cambio de estado con el color del catálogo) e
  "Historial" (línea de tiempo de sólo lectura), y contador real de siniestros. Con esto ninguna
  pestaña del detalle queda con datos de ejemplo.
- **Catálogo**: un estado de siniestro usado ya no se puede eliminar (sólo inactivar).

## Capabilities

### New Capabilities
- `siniestros`: registro de siniestros y cambio de estado con trazabilidad.
- `historial-poliza`: historial completo e inalterable de la póliza.

### Modified Capabilities
- (ninguna)

## Impact

- Nuevo: `apps/polizas/siniestros.py`, `apps/polizas/historial.py`, migración, pruebas,
  `SiniestrosTab.tsx`, `HistorialTab.tsx`, `e2e/specs/hu-030-siniestros-historial.spec.ts`.
- Modificado: `apps/core/models.py` (bitácora inalterable), `apps/polizas` (modelos, contadores,
  `apps.py`, `api_expediente.py`), `config/api.py`, `tests/test_permisos_endpoints.py`,
  `app/src/api/expediente.ts`, `PolizaDetailPage.tsx`.
