# archivos-cliente Specification

## Purpose
Define cómo se adjuntan, descargan y eliminan lógicamente los documentos de la ficha del cliente (cédula, RUT, cámara de comercio, autorización de datos…): formatos y tamaño permitidos, tipo de documento opcional, almacenamiento fuera del repositorio, descarga autenticada, permisos y bitácora.

## Requirements

### Requirement: Carga de archivo del cliente

Quien puede editar clientes (`clientes.editar`) DEBE (MUST) poder cargar en la ficha del cliente
un PDF, JPG, PNG, DOCX o XLSX de hasta 70 MB. El archivo DEBE aparecer en la sección "Archivos del cliente"
con su nombre, tamaño, quién lo subió y cuándo, aumentar el contador de la sección y dejar un
evento en la actividad del cliente. Los archivos DEBEN guardarse fuera del repositorio de código.

#### Scenario: PDF o imagen dentro del límite en la ficha

- **WHEN** el asesor carga un PDF válido en la ficha de un cliente
- **THEN** el archivo aparece en la sección Archivos con nombre, tamaño, autor y fecha, el contador pasa a 1 y la actividad muestra "Cargó el archivo"

### Requirement: Tipo no permitido en archivos del cliente

El sistema DEBE (MUST) rechazar los archivos del cliente que no sean PDF, JPG, PNG, DOCX o XLSX, por extensión
o por contenido, indicando los formatos válidos.

#### Scenario: Archivo con extensión no admitida en la ficha

- **WHEN** el asesor intenta cargar un archivo `.exe` en la ficha del cliente
- **THEN** el sistema lo rechaza indicando que los formatos válidos son PDF, JPG, PNG, DOCX o XLSX y no se agrega nada

### Requirement: Tamaño máximo de archivos del cliente

El sistema DEBE (MUST) rechazar los archivos del cliente de más de 70 MB informando el límite.

#### Scenario: Archivo del cliente que supera el límite

- **WHEN** el asesor intenta cargar en la ficha un PDF de más de 70 MB
- **THEN** el sistema lo rechaza informando que el tamaño máximo es 70 MB

### Requirement: Descarga de archivos del cliente

Todo usuario que ve clientes (`clientes.ver`) DEBE (MUST) poder descargar sus archivos y obtener el
documento original sin alteraciones. La descarga exige sesión y un archivo sólo se alcanza desde
su propio cliente.

#### Scenario: Descarga del documento original del cliente

- **WHEN** el usuario presiona descargar sobre un archivo del cliente
- **THEN** obtiene un archivo con el mismo nombre y exactamente el mismo contenido que se cargó

### Requirement: Tipo de documento opcional

Al cargar, el usuario DEBE (MUST) poder elegir opcionalmente el tipo de documento de una lista
fija: Cédula, RUT, Cámara de comercio, Autorización de datos u Otro. El listado DEBE mostrar el
tipo elegido; un valor fuera de la lista se rechaza.

#### Scenario: Carga con tipo de documento

- **WHEN** el asesor elige "RUT" y carga un PDF
- **THEN** el archivo se lista con el tipo "RUT"

### Requirement: Carga y eliminación de archivos del cliente sujetas a clientes.editar

Sólo quien puede editar clientes (`clientes.editar`: Administrador, Cobros y Técnico) DEBE (MUST)
poder cargar y eliminar sus archivos; el Asesor comercial sólo los consulta. La eliminación es
lógica: el archivo deja de listarse pero se conserva para auditoría, y queda en la actividad del
cliente. Para quien no tiene permiso las acciones no están disponibles y el API responde `403`.

#### Scenario: El asesor comercial intenta eliminar

- **WHEN** un asesor comercial abre la ficha del cliente e intenta eliminar un archivo por el API
- **THEN** la carga y la eliminación no aparecen en la ficha y el API responde `403`

#### Scenario: El Técnico elimina un archivo del cliente

- **WHEN** un usuario Técnico elimina un archivo de la ficha y confirma
- **THEN** el archivo deja de listarse, el contador baja y la actividad muestra "Eliminó el archivo"
