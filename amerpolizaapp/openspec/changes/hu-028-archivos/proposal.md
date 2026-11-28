# HU-028 — Archivos adjuntos de la póliza

## Why

La póliza firmada, el soporte de pago y la cédula del tomador viven en correos y escritorios. Sin
expediente digital, atender una reclamación o una auditoría depende de a quién se le pregunte.
Este cambio adjunta los soportes a la póliza con control de formato, tamaño y permisos.

## What Changes

- **Modelo** `ArchivoPoliza`: nombre original, tamaño, tipo de contenido, huella SHA-256, autor y
  fecha, y marca de eliminación lógica (quién y cuándo).
- **Almacenamiento** fuera del repositorio: `MEDIA_ROOT` configurable con `AMER_MEDIA_ROOT`
  (por defecto `api/media/`, ignorada por Git); las pruebas usan carpetas temporales.
- **Validación** de formato por extensión **y** contenido (PDF, JPG, PNG) y de tamaño (10 MB).
- **Endpoints** `GET/POST /api/polizas/{id}/archivos` (multipart), `GET /api/archivos/{id}/descarga`
  (sólo autenticado y con la póliza visible) y `DELETE /api/archivos/{id}` (eliminación lógica).
- **CSRF**: el API acepta `multipart/form-data` sólo en la ruta de carga, con el encabezado
  `X-AMER-Solicitud` que ya exige.
- **Detalle**: pestaña "Archivos" con la carga, la tabla (nombre, tamaño, quién y cuándo),
  descargar y eliminar, y el contador real.

## Capabilities

### New Capabilities
- `archivos-poliza`: carga, descarga y eliminación lógica de soportes de la póliza.

### Modified Capabilities
- (ninguna)

## Impact

- Nuevo: `apps/polizas/archivos.py`, migración, pruebas,
  `app/src/pages/polizas/expediente/ArchivosTab.tsx`, `e2e/specs/hu-028-archivos.spec.ts`,
  `e2e/fixtures/` (archivos ficticios).
- Modificado: `config/settings/base.py` (MEDIA), `config/api.py`, `apps/usuarios/middleware.py`,
  `apps/polizas` (modelos, contadores, `api_expediente.py`), `app/src/api/client.ts`,
  `app/src/api/expediente.ts`, `PolizaDetailPage.tsx`, `.gitignore`.
