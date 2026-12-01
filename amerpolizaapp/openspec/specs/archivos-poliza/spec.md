# archivos-poliza Specification

## Purpose
Define cómo se adjuntan, descargan y eliminan lógicamente los soportes del expediente de una póliza: formatos y tamaño permitidos, almacenamiento fuera del repositorio, descarga autenticada y permisos.

## Requirements

### Requirement: Carga de archivo válido

Quien puede editar la póliza DEBE (MUST) poder cargar un PDF, JPG, PNG, DOCX o XLSX de hasta 70 MB. El archivo
DEBE aparecer en la pestaña "Archivos" con su nombre, tamaño, quién lo subió y cuándo, aumentar el
contador de la pestaña y dejar un evento en la actividad. Los archivos DEBEN guardarse fuera del
repositorio de código.

#### Scenario: PDF o imagen dentro del límite

- **WHEN** el asesor carga un PDF válido en su póliza
- **THEN** el archivo aparece en la pestaña Archivos con nombre, tamaño, autor y fecha, y el contador pasa a 1

### Requirement: Tipo no permitido

El sistema DEBE (MUST) rechazar los archivos que no sean PDF, JPG, PNG, DOCX o XLSX, por extensión o por
contenido, indicando los formatos válidos.

#### Scenario: Archivo con extensión no admitida

- **WHEN** el asesor intenta cargar un archivo `.exe`
- **THEN** el sistema lo rechaza indicando que los formatos válidos son PDF, JPG, PNG, DOCX o XLSX y no se agrega nada

### Requirement: Tamaño máximo

El sistema DEBE (MUST) rechazar los archivos de más de 70 MB informando el límite.

#### Scenario: Archivo que supera el límite

- **WHEN** el asesor intenta cargar un PDF de más de 70 MB
- **THEN** el sistema lo rechaza informando que el tamaño máximo es 70 MB

### Requirement: Descarga

Todo usuario que ve la póliza DEBE (MUST) poder descargar sus archivos y obtener el documento
original sin alteraciones. La descarga exige sesión.

#### Scenario: Descarga del documento original

- **WHEN** el usuario presiona descargar sobre un archivo de la póliza
- **THEN** obtiene un archivo con el mismo nombre y exactamente el mismo contenido que se cargó

### Requirement: Eliminación sujeta a permiso

Sólo quien puede editar la póliza DEBE (MUST) poder eliminar sus archivos. La eliminación es lógica:
el archivo deja de listarse pero se conserva para auditoría. Para quien no tiene permiso la acción
no está disponible y el API responde `403`.

#### Scenario: Usuario sin permiso intenta eliminar

- **WHEN** un usuario de Cobros abre la pestaña Archivos e intenta eliminar un archivo por el API
- **THEN** la acción de eliminar no aparece y el API responde `403`

### Requirement: Tipo de documento del archivo de la póliza
Al cargar un archivo en la póliza se SHALL poder indicar, de forma opcional, su tipo de documento
de una lista fija: Póliza, Tarjeta de propiedad, Cédula, Contrato u Otro. El tipo SHALL listarse
junto al archivo; un valor fuera de la lista SHALL rechazarse con 422 en `tipo_documento`. Los
archivos cargados antes de esta regla SHALL conservarse sin tipo.

#### Scenario: Carga con tipo de documento
- **WHEN** el asesor carga un PDF en la pestaña Archivos eligiendo «Tarjeta de propiedad»
- **THEN** el archivo se lista con el tipo Tarjeta de propiedad

#### Scenario: Carga de un contrato
- **WHEN** el asesor carga un PDF en la pestaña Archivos eligiendo «Contrato»
- **THEN** el archivo se lista con el tipo Contrato

#### Scenario: Tipo desconocido
- **WHEN** se carga un archivo con un tipo de documento que no está en la lista
- **THEN** el sistema responde 422 en `tipo_documento` y no guarda el archivo
