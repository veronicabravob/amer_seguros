# HU-052 — Documentos adicionales con nombre al crear la póliza y en sus archivos

|  |  |
|---|---|
| **Épica** | E12 — Ajustes pedidos por AMER (02-dic) |
| **Prioridad** | Must |
| **Depende de** | HU-028 (archivos de la póliza), HU-032 (documentos obligatorios), HU-044 (contrato como adicional), HU-020 (permisos) |
| **Tipo** | Mejora del paso 4 del asistente y de la pestaña Archivos |

## Historia

**Como** asesora comercial
**quiero** cargar con la póliza todos los documentos soporte que envió el cliente, cada uno con un
nombre que diga qué es
**para** encontrar después la cámara de comercio, el pagaré o la factura sin abrir cada archivo.

## Pedido textual de AMER (02-dic)

«Con el tema de cargar los archivos, ya se habilitó cuando se crea la póliza, pero hay posibilidad
que se genere como cargar archivo y un espacio para colocar el nombre de qué es el archivo, porque a
veces hay que montar más cosas, no solo los que se discriminan en obligatorios. Entonces que quede
con la opción de cargar más archivos. Ejemplo: donde se relaciona cargar documentos adicionales
habilitar la casilla de cargar otros documentos; una vez cargado, un campo con el nombre del
archivo (para identificar de qué es cada anexo). Porque a veces necesitamos dejar cámaras de
comercio, pagarés, facturas; la idea es que cuando se cargue una póliza se pueda dejar todos los
documentos soportes que enviaron.»

## Contexto

El paso 4 pedía los documentos obligatorios de la línea (HU-032) y ofrecía el contrato como
adicional (HU-044). Cualquier otro soporte había que cargarlo después, uno a uno, en la pestaña
Archivos, donde sólo se identificaba por su nombre original (`scan001.pdf`) y, como mucho, por el
tipo «Otro».

## Criterios de aceptación

### CA-1 — Cargar otros documentos al crear la póliza
**CUANDO** el asesor, en «Documentos adicionales» del paso 4, usa «Cargar otro documento»
**ENTONCES** se agrega una fila con el archivo y el campo «Nombre del documento»; puede repetirlo
las veces que necesite (hasta 20), corregir el nombre o quitar la fila antes de guardar. Al crear
(o renovar) la póliza, cada uno queda en sus archivos con tipo «Otro» y su nombre.

### CA-2 — El nombre es obligatorio
**CUANDO** un documento adicional no tiene nombre, o su archivo no es válido (formato o tamaño)
**ENTONCES** la póliza no se guarda, la fila muestra el error y no queda ningún archivo en disco.

### CA-3 — Nombre del documento en la pestaña Archivos
**CUANDO** el asesor carga un archivo en la pestaña Archivos
**ENTONCES** puede escribir el nombre del documento; si el tipo es «Otro», es obligatorio. La lista
muestra el nombre del documento como título y el nombre original debajo; la descarga se llama
«<nombre del documento>.<extensión>».

### CA-4 — Cambiar el nombre
**CUANDO** quien puede editar la póliza usa «Cambiar nombre» en un archivo
**ENTONCES** el nombre se actualiza (uno de tipo «Otro» no puede quedar vacío) y el historial de la
póliza registra el cambio con quién y cuándo.

## Reglas de negocio

- RN-1 — Formatos (PDF, JPG, PNG, DOCX, XLSX) y tamaño (70 MB por archivo) iguales a los demás
  archivos de la póliza.
- RN-2 — Nombre de hasta 120 caracteres; se quitan espacios repetidos.
- RN-3 — Cargar, renombrar y eliminar exigen `polizas.editar` sobre esa póliza (el Asesor
  comercial, en las suyas). Consultar y descargar, `polizas.ver`.
- RN-4 — La emisión es atómica: si un adicional falla, no queda ni la póliza ni archivos.
- RN-5 — Los archivos ya cargados conservan su nombre original; se les puede poner nombre después.
  Los archivos del cliente (HU-031) no cambian.

## Datos y API

| Método | Ruta | Cambio |
|---|---|---|
| POST | `/api/polizas/con-documentos` y `/{id}/renovar/con-documentos` | `otros_documentos` (repetido) y `otros_nombres` (JSON, mismo orden) → 422 en `otro_documento_<i>` |
| POST | `/api/polizas/{id}/archivos` | `descripcion` (obligatoria con `tipo_documento=otro`) |
| PATCH | `/api/archivos/{id}` | `{descripcion}` → 200 con el archivo; 403 sin `polizas.editar` |
| GET | `/api/polizas/{id}/archivos` | `descripcion` en cada archivo |
| GET | `/api/archivos/{id}/descarga` | Se nombra con el nombre del documento y la extensión del original |

Migración: `polizas/0022_hu052_descripcion_archivo` (columna `descripcion`, vacía en los
anteriores).

## Notas de diseño

Ver `openspec/changes/archive/2026-12-02-hu-052-documentos-adicionales-con-nombre/design.md`. Se
optó por un nombre libre sobre el tipo «Otro» en lugar de ampliar la lista fija de tipos, que
alimenta las reglas de documentos obligatorios.

## Preguntas abiertas para AMER

1. ¿Quieren un catálogo de nombres sugeridos (Cámara de comercio, Pagaré, Factura, RUT…) para
   elegir en lugar de escribir? Serviría para filtrar o reportar por tipo de soporte.
2. ¿Alguno de esos soportes debe volverse obligatorio para ciertos ramos (p. ej. el pagaré en
   Cumplimiento)? Eso iría por la configuración de documentos obligatorios (HU-032).
3. ¿Se deben copiar los documentos adicionales de la póliza anterior al renovar, como el contrato?
   Hoy no se copian.

## Hecho cuando

- [x] Unitarias: emisión con varios adicionales, sin nombre, archivo no válido, tope, renovación,
  multipart, carga con nombre, «Otro» sin nombre, renombrar con historial y permisos, descarga
  (`apps/polizas/tests/test_documentos_adicionales_hu052.py`, matriz de permisos y esquema → modelo).
- [x] Vitest: pestaña Archivos (`ArchivosTab.test.tsx`) y paso 4 (`PolizaCreatePage.test.tsx`).
- [x] E2E `e2e/specs/hu-052-documentos-adicionales.spec.ts`, un test por escenario.
