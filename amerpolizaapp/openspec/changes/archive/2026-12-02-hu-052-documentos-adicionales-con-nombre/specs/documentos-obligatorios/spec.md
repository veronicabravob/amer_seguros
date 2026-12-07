## ADDED Requirements

### Requirement: Otros documentos con nombre al emitir

En «Documentos adicionales» del paso 4 (emisión y renovación) el asistente DEBE (MUST) ofrecer
«Cargar otro documento» para agregar, uno a uno y hasta 20, otros soportes (cámara de comercio,
pagarés, facturas…). Cada uno DEBE llevar su «Nombre del documento» (obligatorio, hasta 120
caracteres), que se puede corregir o quitar antes de guardar. Los formatos y el tamaño son los de
los archivos de la póliza. Se guardan con la póliza como tipo «Otro» con su nombre; sin nombre o
con un archivo no válido la póliza no se guarda (422 en `otro_documento_<i>`) y no quedan archivos.

#### Scenario: Varios documentos adicionales con nombre

- **WHEN** el asesor carga en el paso 4 una cámara de comercio y un pagaré, escribe el nombre de cada uno y crea la póliza
- **THEN** la pestaña Archivos de la nueva póliza lista «Cámara de comercio» y «Pagaré» con tipo Otro

#### Scenario: Documento adicional sin nombre

- **WHEN** el asesor carga otro documento y confirma sin escribir su nombre
- **THEN** la fila pide el nombre del documento y la póliza no se crea
