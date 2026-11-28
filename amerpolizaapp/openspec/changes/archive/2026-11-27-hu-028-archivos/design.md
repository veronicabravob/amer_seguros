## Context

- El API sólo acepta cuerpos `application/json` con `X-AMER-Solicitud: 1` (defensa CSRF de HU-001):
  una carga `multipart/form-data` se rechazaba con 403.
- No había `MEDIA_ROOT` ni almacenamiento de archivos.
- HU-020: todo perfil ve todas las pólizas (`polizas.ver`); editar es `polizas.editar` (el asesor,
  sólo las suyas).

## Goals / Non-Goals

**Goals:** cargar, listar, descargar sin alteraciones y eliminar lógicamente soportes de la
póliza, con validación de formato y tamaño y permisos verificados en el backend.

**Non-Goals:** previsualización, firma electrónica, versionado, OCR, archivos del cliente o del
siniestro, almacenamiento de objetos (S3), purga de eliminados.

## Decisions

### D1 — Dónde se guardan (RN-2, decisión abierta 1)

Carpeta de medios local: `MEDIA_ROOT = AMER_MEDIA_ROOT` o, por defecto, `api/media/` (con
`AMER_DB=e2e`, `api/media-e2e/`). Ambas están en `.gitignore`. El archivo se guarda como
`polizas/<id de la póliza>/<uuid>.<ext>`: el nombre del usuario nunca forma la ruta (sin
*path traversal*) y se conserva aparte para mostrarlo y para la descarga. No se publica `MEDIA_URL`:
la única vía de lectura es el endpoint autenticado (D5). Cambiar a S3 es cambiar el `STORAGES`
de Django sin tocar el modelo.

### D2 — Modelo

`ArchivoPoliza(ModeloAuditable)`: `poliza`, `archivo` (FileField), `nombre` (original, máx. 255),
`tamano` (bytes), `tipo_contenido`, `sha256`, `eliminado`, `eliminado_en`, `eliminado_por`.

### D3 — Validación (RN-1, CA-2, CA-3)

1. Sin archivo o vacío → 422 en `archivo`.
2. Más de 10 MB (10 × 1024 × 1024 bytes) → 422 "supera el tamaño máximo de 10 MB".
3. Extensión distinta de `.pdf`, `.jpg`, `.jpeg`, `.png` → 422 con los formatos válidos.
4. Los primeros bytes deben ser la firma del formato de la extensión (`%PDF-`, `FF D8 FF`,
   `89 50 4E 47 0D 0A 1A 0A`); un `.exe` renombrado a `.pdf` → 422.

El tipo de contenido guardado sale de la extensión validada, no del que declara el navegador.

### D4 — Permisos (CA-5, decisión abierta 2)

- Listar y descargar: `polizas.ver` (todo perfil ve todas las sedes).
- Cargar y eliminar: `polizas.editar` sobre esa póliza (`services.exigir_edicion`): el
  Administrador en todas, el asesor sólo en las suyas; Cobros y Recepción → 403 (auditado). La
  interfaz oculta "Cargar" y "Eliminar" a quien no puede. Sin cambios en la matriz.

### D5 — Descarga (CA-4)

`GET /api/archivos/{id}/descarga` responde el archivo tal cual (`FileResponse`, adjunto, con el
nombre original y el tipo validado). Exige sesión y que la póliza esté en `polizas_visibles`; un
archivo eliminado o inexistente → 404. La interfaz descarga por un enlace al endpoint (la cookie de
sesión viaja sola en el mismo origen).

### D6 — Eliminación lógica (RN-3)

`DELETE /api/archivos/{id}` marca `eliminado` con autor y fecha; el archivo se conserva en disco
para auditoría y deja de listarse, contarse y descargarse. Retención/purga: fuera de alcance.

### D7 — CSRF con multipart

`ProteccionCsrfMiddleware` sigue exigiendo `X-AMER-Solicitud: 1` en todo método no seguro (es lo que
un sitio ajeno no puede enviar sin *preflight*). Además de `application/json`, acepta
`multipart/form-data` **sólo** en `POST /api/polizas/{id}/archivos`. El middleware deja de leer
`request.body` cuando el cuerpo es multipart (Django lo rechazaría por superar
`DATA_UPLOAD_MAX_MEMORY_SIZE`).

### D8 — API

| Método | Ruta | Permiso | Respuestas |
|---|---|---|---|
| GET | `/api/polizas/{id}/archivos` | `polizas.ver` | 200 (más reciente primero) |
| POST | `/api/polizas/{id}/archivos` | `polizas.editar` | 201, 403, 404, 422 |
| GET | `/api/archivos/{id}/descarga` | `polizas.ver` | 200 binario, 404 |
| DELETE | `/api/archivos/{id}` | `polizas.editar` | 204, 403, 404 |

Cada carga y cada eliminación dejan un evento en la actividad de la póliza (`tipo: archivo`).

## Risks / Trade-offs

- El archivo llega completo antes de validarse el tamaño (Django lo pasa a un temporal pasados
  2,5 MB). Un límite en el proxy de producción debe acompañar los 10 MB.
