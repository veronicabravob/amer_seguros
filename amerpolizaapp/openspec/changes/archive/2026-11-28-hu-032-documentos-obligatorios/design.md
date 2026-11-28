## Context

- `ArchivoPoliza` (HU-028) no tiene tipo; `ArchivoCliente` (HU-031) sí (`cedula`, `rut`, …). La
  validación, el almacenamiento con nombre aleatorio y la eliminación lógica viven en
  `apps.core.adjuntos`.
- `RamoPrincipal` es un catálogo simple (HU-005 D13): `CatalogoSimple` + `CAMPOS_PROPIOS`, CRUD
  genérico en `/api/parametros/ramos-principales` con `ramos.ver` / `ramos.gestionar`.
- La emisión (`emision.crear_poliza`) y la renovación (`renovacion.renovar`, que llama a la
  anterior) reciben JSON. El middleware CSRF sólo admite `multipart/form-data` en las dos rutas
  de carga de archivos.
- Hay ~280 pólizas de autos importadas sin documentos y un lote de archivos del sistema anterior
  que `importar_archivos` adjunta sin tipo.

## Goals / Non-Goals

**Goals:** documentos obligatorios configurables por línea; exigirlos en el servidor al emitir y
renovar sin dejar archivos huérfanos; aprovechar la cédula de la ficha del cliente y los
documentos de la póliza anterior; señalar (sin bloquear) las pólizas que ya existen.

**Non-Goals:** vencimiento de documentos, exigir documentos al editar o cambiar el ramo, exigir
documentos del asegurado (sólo del tomador), copiar la cédula a la ficha del cliente, nuevas
acciones en la matriz de permisos.

## Decisions

### D1 — Lista fija de tipos y campo en `ArchivoPoliza`

`TipoDocumentoPoliza` (`TextChoices` en `apps/catalogos/models.py`, junto al ramo principal que
los exige; `ArchivoPoliza.TipoDocumento` es un alias): `poliza` «Póliza», `tarjeta_propiedad`
«Tarjeta de propiedad», `cedula` «Cédula», `otro` «Otro». `ArchivoPoliza.tipo_documento` es
`CharField(blank=True, default="")`: los archivos anteriores quedan vacíos. Se exigen sólo los tres
primeros (`EXIGIBLES`); «Otro» es para lo demás. La carga suelta de la pestaña Archivos acepta el
campo opcional `tipo_documento` (422 fuera de la lista), igual que la del cliente.

### D2 — `RamoPrincipal.documentos_obligatorios` como lista JSON

`JSONField(default=list)` con los valores de `EXIGIBLES`, normalizada al guardar (sin repetidos,
en el orden de la lista fija) y validada en `clean()`. Es un `CAMPO_PROPIO` más del catálogo
simple, así que el CRUD, la bitácora (foto antes/después) y la pantalla genérica lo aceptan sin
código nuevo; el esquema de entrada la restringe a los tres valores (422). Se descartó una tabla
hija (una fila por línea y tipo): obligaba a reescribir el servicio genérico para un dato que es
una lista corta. Para filtrar en SQL (D6) se lee la configuración de las pocas líneas en Python.

Migraciones: `catalogos/0007` agrega el campo; `catalogos/0008` (`RunPython`) deja los tres
documentos en la línea cuyo nombre normalizado sin separadores es `autosvehiculos` («Autos/
Vehículos», «AUTOS / VEHICULOS»…), sin error si no existe; la reversa los vacía.
`polizas/0011` agrega `tipo_documento`. La semilla de demostración repone los mismos documentos
en Autos/Vehículos.

### D3 — Emisión atómica con archivos: endpoints multipart aparte

`POST /api/polizas/con-documentos` y `POST /api/polizas/{id}/renovar/con-documentos` reciben
`multipart/form-data` con el campo `datos` (el mismo JSON de `PolizaIn`) y los archivos
`documento_poliza`, `documento_tarjeta_propiedad` y `documento_cedula`. Un JSON inválido responde
422 como cualquier entrada inválida. Los endpoints JSON existentes no cambian de contrato, pero el
servicio les aplica la misma regla: en una línea con documentos responden 422 con el documento
faltante. Así ninguna ruta crea una póliza sin sus documentos y no se rompen los clientes del API
(pruebas, scripts) para las líneas sin documentos.

Se descartaron: (a) un único endpoint que acepte JSON y multipart — Ninja no admite dos tipos de
cuerpo en una operación y leer `request.body` de un multipart grande supera
`DATA_UPLOAD_MAX_MEMORY_SIZE`; (b) cargar primero los archivos a un área temporal y referenciarlos
al emitir — deja huérfanos si el usuario abandona y necesita limpieza programada.

Atomicidad: el servicio valida todo antes de escribir (campos, número, liquidación, permisos y
cada archivo con `adjuntos.validar`); luego crea la póliza y adjunta los archivos dentro de
`adjuntos.atomico()`, una transacción que además registra cada archivo que `preparar` o `copiar`
escriben en disco y los borra si la transacción se revierte. `renovar` usa el mismo bloque, así
que si falla después de crear la nueva (p. ej. al cerrar la anterior) tampoco quedan archivos.

El middleware CSRF agrega estas dos rutas a `RUTAS_MULTIPART`, sólo con `POST`.

### D4 — Qué cumple cada requisito

`documentos.requeridos(ramo, cliente, origen)` devuelve, por cada tipo exigido por la línea, de
dónde se cumple: `cliente` (cédula no eliminada en la ficha del tomador), `poliza_anterior`
(tarjeta de propiedad o cédula no eliminada en la póliza de origen de una renovación) o `cargar`.
La emisión exige un archivo para cada `cargar`; un archivo de un tipo ya cumplido se acepta y se
guarda igual. `GET /api/polizas/documentos-requeridos?ramo=&cliente=&origen=` (`polizas.ver`)
devuelve esa lista para que el asistente pinte el paso 4 sin repetir la regla.

### D5 — Cédula y renovación

La cédula cargada con la póliza se guarda **sólo en la póliza** (tipo Cédula): no se copia a la
ficha del cliente para no escribir en otro expediente (que exige `clientes.editar`, permiso que
no todos los que emiten tienen) y para no duplicar documentos que el cliente puede tener
actualizados. Si el negocio lo pide, se hace después en la ficha.

En la renovación, la tarjeta de propiedad y la cédula de la póliza anterior se **copian** (archivo
nuevo en `polizas/<id nuevo>/`, mismo nombre, huella y tipo, evento «Tomó el archivo … de la
póliza …»): cada póliza tiene su expediente completo y eliminar un archivo en una no afecta a la
otra. La cédula de la ficha del cliente tiene prioridad sobre la de la póliza anterior (no se
copia nada). La póliza nueva siempre se carga.

### D6 — Pendientes: calculados, nunca guardados

`pendientes(poliza)` = tipos exigidos por la línea actual − tipos de sus archivos no eliminados −
`cedula` si el tomador la tiene en su ficha. Al no guardarse, cambiar el ramo, cambiar la
configuración o eliminar un archivo se reflejan al instante y no hay datos que migrar. El detalle
agrega `documentos: {exigidos, pendientes}`; cada fila del listado `documentos_pendientes`
(calculado para la página con dos consultas: tipos de archivo por póliza y tomadores con cédula).
El filtro `?documentos=pendientes` se traduce a SQL: por cada tipo exigido por alguna línea,
`ramo__ramo_principal__in=<líneas que lo exigen>` y `NOT EXISTS` archivo de ese tipo (y, para la
cédula, `NOT EXISTS` cédula en el tomador). Funciona igual en SQLite y PostgreSQL.

### D7 — Interfaz

- Configuración → Ramos principales: columna «Documentos obligatorios» e interruptores (uno por documento) en el modal.
- Asistente, paso 4: tarjeta «Documentos obligatorios» con una fila por documento (cargar,
  cambiar o quitar el archivo; «Ya está en la ficha del cliente» o «Se toma de la póliza
  anterior» cuando aplica). Guardar sin un documento marca la fila y no envía. La emisión usa
  siempre los endpoints multipart. Los archivos no se guardan en el borrador.
- Detalle: aviso «Documentos pendientes» con la lista sobre las pestañas.
- Listado: etiqueta «DOCS» en la fila (con la lista en el título) y selector «Documentos
  pendientes» en la barra de filtros.
- Pestaña Archivos: el selector de tipo de `ArchivosAdjuntos` (prop `tipos`) también en la póliza;
  al cargar o eliminar se recarga el detalle, así que el aviso se actualiza.

### D8 — Importación

`tipo_documento_poliza(nombre, numero)`: Póliza si el nombre sin extensión normalizado es igual al
número de la póliza normalizado; si no, «tarjeta»/«propiedad» → Tarjeta de propiedad,
«cedula» → Cédula, lo demás Otro. Si el archivo ya está (misma huella) y su tipo está vacío, al
aplicar se completa el tipo (resultado «tipo completado»); en simulación sólo se informa.

### D9 — Pruebas existentes

Las pruebas de emisión anteriores usan la línea Autos/Vehículos de la migración. Un fixture
`autouse` de `apps/polizas/tests/conftest.py` vacía los documentos obligatorios de todas las
líneas en esas pruebas; las de HU-032 los configuran explícitamente. Las E2E de emisión y
renovación de autos cargan los documentos con `e2e/fixtures/poliza-ficticia.pdf`.

## Risks / Trade-offs

- [Dos endpoints de emisión] → mismo servicio y misma regla; el JSON queda para integraciones y
  líneas sin documentos. Documentado en el docstring y en `/api/docs`.
- [Copiar archivos en la renovación duplica bytes] → como mucho dos archivos de 10 MB por
  renovación; a cambio, expedientes independientes.
- [El filtro lee la configuración de todas las líneas] → son decenas de filas; una consulta.
- [Archivos eliminados del disco por fallo del propio borrado] → se registran en el log; no
  afectan la consistencia de la base.

## Migration Plan

`migrate` en cada base. En la base migrada, `importar_archivos --aplicar` vuelve a correr sobre el
mismo lote para completar el tipo de los archivos ya adjuntos. Rollback: `migrate polizas 0010` y
`migrate catalogos 0006` (las columnas nuevas se eliminan; los archivos se conservan).

## Open Questions

Ninguna.
