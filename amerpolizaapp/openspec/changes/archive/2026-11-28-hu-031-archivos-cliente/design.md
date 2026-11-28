## Context

- HU-028 dejó en `apps/polizas/archivos.py` la validación (extensión + firma de contenido, 10 MB),
  el almacenamiento en `MEDIA_ROOT`/`AMER_MEDIA_ROOT` con nombre aleatorio, la descarga
  autenticada (`FileResponse`) y la eliminación lógica, atados al modelo `ArchivoPoliza`.
- El middleware CSRF sólo aceptaba `multipart/form-data` en `POST /api/polizas/{id}/archivos`.
- Matriz de HU-020: `clientes.ver` todos los perfiles; `clientes.crear` Administrador, Asesor y
  Recepción; `clientes.editar` Administrador y Asesor, con alcance total (sin dueño por cliente).

## Goals / Non-Goals

**Goals:** adjuntar, listar, descargar y eliminar lógicamente documentos del cliente con las
mismas reglas de HU-028 y un tipo de documento opcional, sin tocar el comportamiento de HU-028.

**Non-Goals:** previsualización, vencimiento de documentos (p. ej. RUT desactualizado), exigir
documentos por tipo de cliente, mover archivos entre cliente y póliza, almacenamiento S3.

## Decisions

### D1 — Modelo separado `ArchivoCliente` en lugar de un adjunto genérico

Se descartó convertir `ArchivoPoliza` en un adjunto genérico con dueño (póliza **o** cliente, por
dos llaves foráneas o por `GenericForeignKey`): obligaba a migrar los datos y la tabla de HU-028,
a volver anulable la llave de la póliza y a revisar todas sus consultas, contadores y pruebas. Una
tabla nueva `clientes_archivocliente` es una migración puramente aditiva: los datos existentes y
la migración `polizas/0008` no se tocan, y cada modelo conserva su llave foránea obligatoria. Lo
que se comparte es la lógica (D2), no la tabla.

Campos: los de `ArchivoPoliza` (`archivo`, `nombre`, `tamano`, `tipo_contenido`, `sha256`,
`eliminado`, `eliminado_en`, `eliminado_por`) más `cliente` y `tipo_documento` (texto vacío o uno
de `cedula`, `rut`, `camara_comercio`, `autorizacion_datos`, `otro`). Ruta interna:
`clientes/<id del cliente>/<uuid>.<ext>`.

### D2 — Servicio compartido `apps.core.adjuntos`

`validar`, `nombre_limpio`, `huella`, `preparar(registro, archivo)`, `marcar_eliminado` y
`respuesta_descarga`, más las constantes y mensajes. `apps.polizas.archivos` los usa y los
reexporta con los mismos nombres, así que sus pruebas y endpoints quedan intactos.

### D3 — API

| Método | Ruta | Permiso | Respuestas |
|---|---|---|---|
| GET | `/api/clientes/{id}/archivos` | `clientes.ver` | 200 (más reciente primero), 404 |
| POST | `/api/clientes/{id}/archivos` (multipart: `archivo`, `tipo_documento` opcional) | `clientes.editar` | 201, 403, 404, 422 |
| GET | `/api/clientes/{id}/archivos/{archivo_id}/descarga` | `clientes.ver` | 200 binario, 404 |
| DELETE | `/api/clientes/{id}/archivos/{archivo_id}` | `clientes.editar` | 204, 403, 404 |

Las rutas cuelgan del cliente: un archivo sólo se alcanza por su propio cliente (otro id → 404) y
un borrador (HU-009) no tiene archivos (404). El servicio vuelve a verificar `clientes.editar`
además del decorador.

### D4 — Permisos

Sin cambios en la matriz. Recepción puede crear clientes pero no editarlos, por eso consulta y
descarga los archivos pero no carga ni elimina (403 auditado). Cobros, igual. En la interfaz,
`usePuede()` oculta "Cargar archivo", el selector de tipo y "Eliminar".

### D5 — Bitácora

Cada carga y cada eliminación escriben en la bitácora del cliente (`clientes.Cliente`,
`tipo: archivo`), así que aparecen en "Actividad reciente" de la ficha.

### D6 — CSRF

`RUTAS_MULTIPART` agrega `^/api/clientes/\d+/archivos/?$`, sólo con `POST` y con el encabezado
`X-AMER-Solicitud: 1`. Ninguna otra ruta de clientes acepta multipart.

### D7 — Interfaz

La tabla de la pestaña Archivos de la póliza se extrae a `components/archivos/ArchivosAdjuntos`
(fuente de datos por props). `ArchivosTab` la usa para la póliza y la ficha del cliente la usa en
una tarjeta "Archivos del cliente" con contador (`pz-count`), el selector "Tipo de documento" y la
columna "Tipo".

## Risks / Trade-offs

- Dos tablas con los mismos campos: un cambio de esquema común se hace dos veces. Se acepta a
  cambio de no migrar los datos de HU-028.
- Igual que en HU-028, el archivo llega completo antes de validarse el tamaño; el proxy de
  producción debe limitar el cuerpo.
