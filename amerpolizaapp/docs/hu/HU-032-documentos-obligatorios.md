# HU-032 — Documentos obligatorios por ramo principal

|  |  |
|---|---|
| **Épica** | E9 — Expediente |
| **Prioridad** | Must (pedido del cliente) |
| **Depende de** | HU-005, HU-014, HU-016, HU-028, HU-031 |

## Historia

**Como** asesor comercial
**quiero** que una póliza de autos no se pueda guardar sin la póliza, la tarjeta de propiedad y la cédula
**para** que el expediente de cada póliza quede completo desde que se carga.

## Contexto en el prototipo

- Configuración → Ramos principales (`/configuracion/ramos-principales`, HU-005): cada línea elige
  sus documentos obligatorios.
- Asistente de emisión (`/polizas/nueva`, HU-014) y de renovación (`/polizas/:id/renovar`,
  HU-016): el paso 4 pide los documentos antes de guardar.
- Detalle de la póliza (HU-013): aviso «Documentos pendientes»; pestaña Archivos (HU-028) con
  tipo de documento.
- Listado de pólizas (HU-012): marca «DOCS» en la fila y filtro «Documentos pendientes».

## Criterios de aceptación

### CA-1 — Configurar los documentos de una línea
**CUANDO** el administrador marca en un ramo principal los documentos obligatorios (Póliza, Tarjeta de propiedad, Cédula)
**ENTONCES** la línea queda con esos documentos y el listado de ramos principales los muestra; Autos/Vehículos viene con los tres.

### CA-2 — No se guarda sin los documentos
**CUANDO** se intenta crear una póliza de una línea con documentos obligatorios sin cargarlos
**ENTONCES** el asistente marca los que faltan y la póliza no se crea; el API responde 422 aunque se llame directamente.

### CA-3 — Se guarda con los documentos
**CUANDO** se crea la póliza cargando los documentos obligatorios
**ENTONCES** la póliza se crea y su pestaña Archivos lista cada documento con su tipo; si algo falla no queda ni la póliza ni ningún archivo.

### CA-4 — Cédula desde la ficha del cliente
**CUANDO** el tomador ya tiene su cédula en la ficha (HU-031)
**ENTONCES** el asistente muestra «Ya está en la ficha del cliente» y no la pide.

### CA-5 — Renovación
**CUANDO** se renueva una póliza de autos
**ENTONCES** se exige cargar la póliza nueva; la tarjeta de propiedad y la cédula de la póliza anterior cuentan y se copian a la nueva.

### CA-6 — Pólizas existentes
**CUANDO** una póliza registrada antes (p. ej. importada) no tiene los documentos que exige su línea
**ENTONCES** no se bloquea: su detalle muestra «Documentos pendientes» con la lista, el listado la marca y el filtro «Documentos pendientes» la encuentra.

### CA-7 — Tipo de documento al cargar
**CUANDO** se carga un archivo en la pestaña Archivos eligiendo su tipo
**ENTONCES** se lista con ese tipo y, si era un documento pendiente, deja de estarlo.

## Reglas de negocio

- RN-1 — Tipos de documento de la póliza (lista fija): Póliza, Tarjeta de propiedad, Cédula y Otro.
  Una línea sólo puede exigir los tres primeros. Los archivos anteriores quedan sin tipo.
- RN-2 — Configurar los documentos exige `ramos.gestionar` (matriz de HU-020).
- RN-3 — La regla la aplica el servidor en toda emisión y renovación; la creación con archivos es
  atómica.
- RN-4 — La cédula vale si el tomador tiene una cédula no eliminada en su ficha. La cédula cargada
  con la póliza se guarda sólo en la póliza.
- RN-5 — Cambiar el ramo de una póliza, cambiar la configuración de la línea o eliminar un archivo
  no se bloquea: la póliza pasa a mostrar sus documentos pendientes (se calculan, no se guardan).
- RN-6 — `importar_archivos` deduce el tipo por el nombre del archivo (número de la póliza →
  Póliza; «tarjeta»/«propiedad» → Tarjeta de propiedad; «cedula» → Cédula; lo demás, Otro) y, al
  volver a correr, completa el tipo de los archivos ya adjuntos sin tipo.

## Datos y API (Django Ninja)

| Método | Ruta | Descripción |
|---|---|---|
| PUT | `/api/parametros/ramos-principales/{id}` | Campo `documentos_obligatorios` (`poliza`, `tarjeta_propiedad`, `cedula`) |
| POST | `/api/polizas/con-documentos` | Emisión multipart: `datos` (JSON de la emisión) y `documento_<tipo>` |
| POST | `/api/polizas/{id}/renovar/con-documentos` | Renovación multipart con los mismos campos |
| GET | `/api/polizas/documentos-requeridos?ramo=&cliente=&origen=` | Qué documentos pide la emisión y de dónde se cumplen |
| GET | `/api/polizas?documentos=pendientes` | Filtro del listado; cada fila trae `documentos_pendientes` |
| POST | `/api/polizas/{id}/archivos` | Campo opcional `tipo_documento` |

## Hecho cuando

- [x] Unitarias: configuración, emisión y renovación con y sin documentos, atomicidad (sin
  archivos huérfanos), cédula del cliente, pendientes y filtro, CSRF, migraciones e importación.
- [x] E2E `e2e/specs/hu-032-documentos-obligatorios.spec.ts`: configurar una línea, emitir
  bloqueado y con documentos, cédula desde el cliente, renovación y póliza anterior con
  «Documentos pendientes».
