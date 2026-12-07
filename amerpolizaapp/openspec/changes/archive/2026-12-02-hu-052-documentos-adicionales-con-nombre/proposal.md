# HU-052 — Documentos adicionales con nombre

## Why

AMER (02-dic): al crear la póliza ya se cargan los documentos obligatorios de la línea y el
contrato, pero «a veces hay que montar más cosas»: cámaras de comercio, pagarés, facturas… Piden
«cargar otro documento» tantas veces como haga falta y, para cada uno, un campo con el nombre que
identifique de qué es el anexo. Hoy un archivo sólo se identifica por su nombre original
(`scan001.pdf`) y, como mucho, por el tipo «Otro», que no dice qué es.

## What Changes

- **Nombre del documento** (`ArchivoPoliza.descripcion`, hasta 120 caracteres): opcional en los
  tipos de la lista, **obligatorio en «Otro»**. Se muestra como etiqueta principal del archivo (el
  nombre original queda debajo, en pequeño), nombra la descarga («Pagaré.pdf») y la actividad
  («Cargó el archivo Pagaré (scan002.pdf)»).
- **Asistente, paso 4 · Documentos adicionales**: «Cargar otro documento» agrega una fila por
  archivo con su campo «Nombre del documento» (obligatorio), editable y removible antes de guardar;
  hasta 20 por emisión. Viajan con la póliza en el mismo multipart (`otros_documentos` +
  `otros_nombres`) y se guardan como tipo «Otro». También en la renovación.
- **Pestaña Archivos**: al cargar, un campo «Nombre del documento» (obligatorio si el tipo es
  «Otro»); en cada fila, «Cambiar nombre» (permiso `polizas.editar`) con el cambio en la actividad.
- **API**: `POST /api/polizas/{id}/archivos` acepta `descripcion`; `PATCH /api/archivos/{id}`
  `{descripcion}`; `ArchivoOut.descripcion`; la descarga usa el nombre del documento con la
  extensión del original. Errores por fila del asistente: 422 en `otro_documento_<i>`.
- Se respetan el límite de 70 MB y los formatos PDF, JPG, PNG, DOCX y XLSX.

## Capabilities

### New Capabilities

(ninguna)

### Modified Capabilities

- `archivos-poliza`: nombre del documento al cargar, en la lista, en la descarga y editable.
- `documentos-obligatorios`: otros documentos con nombre al emitir y renovar.

## Impact

- Migración `polizas/0022_hu052_descripcion_archivo` (columna con valor por omisión vacío: los
  archivos anteriores quedan sin nombre y se muestran con el original).
- `api/apps/polizas/{models,archivos,documentos,emision,renovacion,api,api_expediente,schemas_expediente}.py`,
  `apps/core/adjuntos.py` (`respuesta_descarga` con nombre).
- `app/src/components/archivos/ArchivosAdjuntos.tsx` (`conDescripcion`, sólo lo activa la póliza:
  los archivos del cliente no cambian), `ArchivosTab.tsx`, `DocumentosObligatorios.tsx`,
  `PolizaCreatePage.tsx`, `api/emision.ts`, `api/expediente.ts`.
