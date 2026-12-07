# Diseño — HU-052 documentos adicionales con nombre

## D1 — Un campo en el archivo, no un catálogo

`ArchivoPoliza.descripcion` (texto libre, 120) en lugar de ampliar la lista fija de tipos: AMER
nombró cámaras de comercio, pagarés y facturas, pero «más cosas» es abierto y la lista fija
alimenta reglas (documentos exigidos por la línea, pendientes). Los adicionales se guardan con tipo
«Otro» y el nombre dice qué son. Si AMER quiere estandarizar los nombres (para filtrar o reportar),
un catálogo de nombres sugeridos puede alimentar el mismo campo (pregunta abierta).

## D2 — Obligatorio sólo en «Otro»

En «Póliza», «Tarjeta de propiedad», «Cédula» o «Contrato» el tipo ya identifica el documento: el
nombre es opcional. En «Otro» (y en todo adicional del asistente) es obligatorio: sin él el
archivo no se distingue. El servicio normaliza espacios, quita caracteres de control y rechaza más
de 120 (el esquema del `PATCH` declara el mismo límite).

## D3 — Multipart de la emisión

Los obligatorios viajan en `documento_<tipo>` (HU-032). Los adicionales van en `otros_documentos`
(campo repetido, en orden) y sus nombres en `otros_nombres` (JSON con una cadena por archivo, mismo
orden). Se emparejan por posición; si faltan nombres o archivos, la fila incompleta da 422 en
`otro_documento_<i>`, que el asistente muestra en esa fila. Todo se valida antes de escribir y la
emisión es atómica con limpieza de archivos (`adjuntos.atomico`, HU-032 D3): si algo falla no
quedan ni la póliza ni archivos. Tope de 20 adicionales por emisión (cada uno hasta 70 MB).

## D4 — Mostrar y descargar

La tabla muestra `descripcion` como título y el nombre original en la línea secundaria junto al
tamaño. La descarga se nombra `<descripcion><extensión del original>` (con `/` y `\` cambiados por
`-`), tanto en el `Content-Disposition` del backend como en el atributo `download` del enlace.

## D5 — Renombrar

`PATCH /api/archivos/{id}` con `polizas.editar` y `exigir_edicion` (las mismas reglas que eliminar).
Sin cambios no escribe; con cambios deja un evento `editar` de tipo archivo con
`cambios: {"nombre del documento": {antes, despues}}`, que el historial de la póliza ya muestra.

## D6 — Componente compartido

`ArchivosAdjuntos` lo usan la póliza y la ficha del cliente. El nombre del documento se activa con
`conDescripcion` y `fuente.renombrar`; la ficha del cliente no los pasa y sigue igual.
