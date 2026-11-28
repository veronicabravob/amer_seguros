# HU-027 — Anexos de póliza

## Why

Una póliza vigente cambia (valor asegurado, prima, prórroga, inclusiones) y hoy esos cambios se
registran por fuera: la póliza deja de reflejar la realidad. El anexo es la forma de modificarla
dejando constancia y conservando los valores anteriores.

## What Changes

- **Modelo** `Anexo` de la póliza: consecutivo por póliza, motivo (catálogo de HU-006 con la marca
  "Creación de anexo"), fecha, descripción, nueva prima neta y nuevo valor asegurado opcionales, y
  la liquidación anterior y la nueva congeladas en el anexo.
- **Endpoints** `GET/POST /api/polizas/{id}/anexos`: consultar con `polizas.ver`, registrar con el
  permiso de edición de esa póliza (HU-020: el asesor sólo las suyas).
- **Reglas**: sólo pólizas en vigor (Vigente o Por vencer; nunca Vencida, Cancelada ni Renovada),
  fecha dentro de la vigencia, motivo activo con la marca de anexo.
- **Nueva liquidación** (HU-015) cuando el anexo cambia prima o valor asegurado: se liquida otra vez
  con los porcentajes congelados en la póliza; la póliza muestra los valores nuevos y los anteriores
  quedan en el anexo y en la actividad.
- **Detalle**: pestaña "Anexos" con la tabla, el alta en un modal y el contador real.
- **Catálogo**: un motivo usado por un anexo ya no se puede eliminar (sólo inactivar).

## Capabilities

### New Capabilities
- `anexos-poliza`: registro y consulta de anexos de una póliza.

### Modified Capabilities
- `liquidacion-polizas`: nueva liquidación por anexo sin perder la anterior.

## Impact

- Nuevo: `apps/polizas/anexos.py`, `apps/polizas/api_expediente.py`, migración, pruebas,
  `app/src/api/expediente.ts`, `app/src/pages/polizas/expediente/AnexosTab.tsx`,
  `e2e/specs/hu-027-anexos.spec.ts`.
- Modificado: `apps/polizas` (modelos, contadores, `apps.py`), `config/api.py`,
  `tests/test_permisos_endpoints.py`, `PolizaDetailPage.tsx`.
