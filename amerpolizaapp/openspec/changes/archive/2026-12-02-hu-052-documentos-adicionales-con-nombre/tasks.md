## 1. Backend

- [x] 1.1 `ArchivoPoliza.descripcion` (120) y migración `0022_hu052_descripcion_archivo`
- [x] 1.2 `documentos.limpiar_descripcion`, `verificar_otros` y `adjuntar_otros` (tipo Otro, tope 20, atómico)
- [x] 1.3 `crear_poliza`/`renovar` con `otros`; multipart `otros_documentos` + `otros_nombres` en emisión y renovación
- [x] 1.4 `archivos.subir(descripcion)`, `renombrar`, `nombre_descarga`; `PATCH /api/archivos/{id}`; `ArchivoOut.descripcion`
- [x] 1.5 pytest: emisión con varios, sin nombre, archivo no válido, tope, renovación, API, carga, renombrar, permisos, descarga; matriz de permisos y esquema → modelo

## 2. Frontend

- [x] 2.1 `ArchivosAdjuntos` con `conDescripcion` (campo al cargar, etiqueta principal, descarga, «Cambiar nombre»)
- [x] 2.2 Paso 4: «Cargar otro documento» con filas de nombre obligatorio, quitar y errores por fila
- [x] 2.3 Vitest de la pestaña Archivos y del asistente

## 3. E2E

- [x] 3.1 `e2e/specs/hu-052-documentos-adicionales.spec.ts`: un `test()` por escenario

## 4. Cierre

- [x] 4.1 `docs/hu/HU-052-documentos-adicionales-con-nombre.md`
- [x] 4.2 Gate: ruff, makemigrations --check, pytest, tsc, oxlint, vitest, e2e
- [x] 4.3 Archivar el cambio y fusionar las specs
