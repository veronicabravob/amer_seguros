## ADDED Requirements

### Requirement: Nombre del documento del archivo de la póliza

Al cargar un archivo en la póliza se DEBE (MUST) poder escribir el nombre del documento («Cámara
de comercio», «Pagaré»…), de hasta 120 caracteres; es obligatorio cuando el tipo es «Otro» (422 en
`descripcion`) y opcional en los demás. La lista DEBE mostrar el nombre del documento como etiqueta
principal con el nombre original debajo, y la descarga DEBE nombrarse con el nombre del documento y
la extensión del original. Quien puede editar la póliza DEBE poder cambiar el nombre del documento
de un archivo ya cargado (sin dejar vacío uno de tipo «Otro»), y el cambio DEBE quedar en la
actividad de la póliza. Los archivos anteriores conservan su nombre original.

#### Scenario: Carga de un documento «Otro» con su nombre

- **WHEN** el asesor carga un PDF en la pestaña Archivos con el tipo «Otro» y el nombre «Cámara de comercio»
- **THEN** el archivo se lista como «Cámara de comercio» con el nombre original debajo y se descarga como «Cámara de comercio.pdf»

#### Scenario: «Otro» sin nombre

- **WHEN** el asesor elige el tipo «Otro» y carga un archivo sin escribir el nombre del documento
- **THEN** el archivo no se carga, se pide el nombre del documento y el API responde 422 en `descripcion`

#### Scenario: Cambiar el nombre de un archivo cargado

- **WHEN** el asesor usa «Cambiar nombre» en un archivo de su póliza y escribe «Pagaré»
- **THEN** el archivo se lista como «Pagaré» y el historial de la póliza registra el cambio con quién y cuándo
