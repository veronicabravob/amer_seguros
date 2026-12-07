# HU-031 — Archivos del cliente

|  |  |
|---|---|
| **Épica** | E9 — Expediente |
| **Prioridad** | Should |
| **Depende de** | HU-010, HU-028 |

## Historia

**Como** asesor comercial
**quiero** adjuntar los documentos del cliente (cédula, RUT, cámara de comercio, autorización de datos, etc.) en su ficha
**para** tener la documentación del cliente en un solo lugar.

## Contexto en el prototipo

Ficha del cliente (`/clientes/:id`, HU-010): nueva sección "Archivos del cliente" con contador,
entre "Pólizas del cliente" y "Actividad reciente". Reutiliza la tabla de la pestaña Archivos de la
póliza (HU-028).

## Criterios de aceptación

### CA-1 — Cargar archivo
**CUANDO** el asesor sube un PDF o imagen válida en la ficha del cliente
**ENTONCES** el archivo aparece en la sección Archivos con nombre, tamaño, quién lo subió y cuándo, y el contador aumenta.

### CA-2 — Tipo no permitido
**CUANDO** intenta subir un tipo no permitido (por ejemplo `.exe`)
**ENTONCES** el sistema lo rechaza indicando los formatos válidos.

### CA-3 — Tamaño máximo
**CUANDO** el archivo supera el tamaño máximo
**ENTONCES** el sistema lo rechaza informando el límite.

### CA-4 — Descargar
**CUANDO** presiona descargar sobre un archivo
**ENTONCES** obtiene el documento original sin alteraciones, por un endpoint que exige sesión.

### CA-5 — Eliminar con permiso
**CUANDO** un usuario sin permiso (por ejemplo el asesor comercial, HU-049) intenta eliminar un archivo
**ENTONCES** la acción no está disponible y la API responde 403.

### CA-6 — Tipo de documento
**CUANDO** el asesor carga un archivo eligiendo un tipo de documento (opcional)
**ENTONCES** el archivo se lista con ese tipo: Cédula, RUT, Cámara de comercio, Autorización de datos u Otro.

## Reglas de negocio

- RN-1 — Formatos permitidos: PDF, JPG, PNG; máximo 70 MB por archivo (las mismas de HU-028).
- RN-2 — Los archivos se guardan fuera del repositorio de código, en la carpeta de medios (`AMER_MEDIA_ROOT`).
- RN-3 — Eliminar es lógico: el archivo deja de listarse pero se conserva para auditoría.
- RN-4 — Permisos (matriz de HU-020): ver y descargar exige `clientes.ver` (todos los perfiles);
  cargar y eliminar exigen `clientes.editar` (Administrador y Asesor). Recepción crea clientes pero
  no los edita, así que sólo consulta los archivos.
- RN-5 — Cargar y eliminar quedan en la bitácora del cliente y se ven en su "Actividad reciente".
- RN-6 — El tipo de documento es opcional y sólo admite los valores de la lista fija.

## Datos y API (Django Ninja)

| Método | Ruta | Descripción |
|---|---|---|
| GET/POST | `/api/clientes/{id}/archivos` | Listar y cargar (multipart, campo opcional `tipo_documento`) |
| GET | `/api/clientes/{id}/archivos/{archivo_id}/descarga` | Descarga autenticada del original |
| DELETE | `/api/clientes/{id}/archivos/{archivo_id}` | Eliminación lógica |

## Hecho cuando

- [x] Unitarias: validación de tipo y tamaño, tipo de documento, eliminación lógica, permisos y bitácora.
- [x] E2E `e2e/specs/hu-031-archivos-cliente.spec.ts`: carga con `setInputFiles` y verificación en el listado.
