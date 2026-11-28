# HU-031 — Archivos del cliente

## Why

La cédula, el RUT, la cámara de comercio y la autorización de datos del cliente siguen en correos
y carpetas personales. HU-028 ya resolvió el expediente documental de la póliza; el cliente
necesita lo mismo en su ficha para que su documentación esté en un solo lugar.

## What Changes

- **Servicio compartido** `apps/core/adjuntos.py`: validación por extensión y contenido, límite de
  10 MB, almacenamiento con nombre aleatorio en `MEDIA_ROOT`, eliminación lógica y descarga, que
  antes vivían en `apps/polizas/archivos.py`. HU-028 lo usa sin cambiar su comportamiento ni sus
  endpoints.
- **Modelo** `ArchivoCliente` (tabla nueva) con los mismos campos que `ArchivoPoliza` y un tipo de
  documento opcional: Cédula, RUT, Cámara de comercio, Autorización de datos u Otro.
- **Endpoints** `GET/POST /api/clientes/{id}/archivos`,
  `GET /api/clientes/{id}/archivos/{archivo_id}/descarga` y
  `DELETE /api/clientes/{id}/archivos/{archivo_id}`.
- **Permisos** (matriz de HU-020, sin cambios): consultar con `clientes.ver`; cargar y eliminar con
  `clientes.editar` (Administrador y Asesor). Recepción sólo consulta.
- **Bitácora**: cargar y eliminar quedan en la actividad del cliente.
- **CSRF**: `multipart/form-data` también en `POST /api/clientes/{id}/archivos`.
- **Ficha del cliente**: sección "Archivos del cliente" con contador, que reutiliza la tabla de la
  pestaña Archivos de la póliza.

## Capabilities

### New Capabilities
- `archivos-cliente`: carga, descarga y eliminación lógica de los documentos del cliente.

### Modified Capabilities
- (ninguna)

## Impact

- Nuevo: `apps/core/adjuntos.py`, `apps/clientes/archivos.py`, migración
  `clientes/0003_archivo_cliente`, pruebas, `app/src/components/archivos/ArchivosAdjuntos.tsx`,
  `app/src/api/archivosCliente.ts`, `e2e/specs/hu-031-archivos-cliente.spec.ts`.
- Modificado: `apps/polizas/archivos.py` y `api_expediente.py` (usan el servicio compartido),
  `apps/clientes` (modelo, esquema, endpoints), `apps/usuarios/middleware.py`,
  `tests/test_permisos_endpoints.py`, `ArchivosTab.tsx`, `ClienteDetailPage.tsx`.
