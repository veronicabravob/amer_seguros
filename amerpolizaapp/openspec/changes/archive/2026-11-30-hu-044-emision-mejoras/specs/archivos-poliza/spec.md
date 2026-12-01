## MODIFIED Requirements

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
