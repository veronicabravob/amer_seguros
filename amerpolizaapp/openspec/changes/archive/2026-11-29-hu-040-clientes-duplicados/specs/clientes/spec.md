## ADDED Requirements

### Requirement: Aviso de posibles duplicados en el alta

Al crear un cliente la pantalla DEBE (MUST) avisar de los clientes registrados con el mismo nombre
(sin mayúsculas, acentos ni puntuación sobrante, de al menos dos palabras), el mismo teléfono o
correo (si no los comparten más de tres clientes), el mismo número de documento con cualquier tipo
o un documento casi igual con el mismo nombre, con un enlace a la ficha de cada uno y el motivo.
El aviso NO DEBE impedir crear el cliente.

#### Scenario: Mismo nombre y teléfono

- **WHEN** se escriben los nombres, apellidos y teléfono de un cliente ya registrado sin documento
- **THEN** el formulario muestra «Este cliente podría estar ya registrado» con su nombre enlazado a la ficha y los motivos «Mismo nombre, Mismo teléfono»
- **AND** el usuario puede crear el cliente de todas formas

#### Scenario: Mismo número con otro tipo de documento

- **WHEN** se escribe un número de documento que ya tiene un cliente con otro tipo
- **THEN** el aviso lo lista con el motivo «Mismo número de documento con otro tipo»

### Requirement: Unificación de clientes duplicados

Un comando DEBE (MUST) unir clientes duplicados en uno que se conserva: simulación por omisión, una
transacción con `--aplicar` y seguro de repetir. DEBE mover al que se conserva toda relación con
los absorbidos (pólizas como tomador y asegurado, archivos, notificaciones y la procedencia de la
importación), completar sus campos vacíos sin sobrescribir, guardar lo distinto en sus
observaciones, dejar constancia en la bitácora de cada uno y borrar los absorbidos. Con
`--documento` fija el documento confirmado. NO DEBE unir clientes de tipo distinto (salvo un
absorbido sin documento), de nombre distinto, con documentos válidos distintos o con NIT de otra
base. Con `--sugerir` DEBE listar, sin cambiar nada, los posibles duplicados clasificados en
claros, ambiguos y homónimos con su evidencia.

#### Scenario: Unir sin perder nada

- **WHEN** se unifica un cliente sin documento con dos registros creados desde pólizas
- **THEN** el que se conserva tiene las pólizas, archivos, notificaciones y procedencia de los otros
- **AND** sus observaciones guardan los documentos y nombres descartados y los absorbidos ya no existen

#### Scenario: Personas distintas

- **WHEN** se intenta unificar dos personas con el mismo nombre y documentos válidos distintos
- **THEN** el comando se niega y no cambia nada

#### Scenario: Sugerencias

- **WHEN** se corre `--sugerir`
- **THEN** lista los grupos claros con el comando sugerido, los ambiguos y los homónimos, sin cambiar la base

### Requirement: Importación sin clientes duplicados

La importación del sistema anterior DEBE (MUST) limpiar la puntuación sobrante de los nombres y NO DEBE
crear un cliente desde una póliza cuando su tomador es una persona que ya está, aunque su documento
no coincida: lo reconoce por el nombre cuando es el de un único cliente y ese cliente no tiene
documento, uno de los documentos no es una cédula plausible (p. ej. el teléfono) o difieren por un
error de digitación. El documento de un cliente sin documento se completa sólo si todas sus pólizas
dan el mismo. En el listado, la fila del mismo cliente que el único otro de igual nombre (sin
documento, con el teléfono como documento, con el NIT en el nombre o con el NIT mal escrito) se une
a él. Empresas y dos personas con documentos válidos distintos nunca se unen por nombre. Cada caso
queda en el reporte, y una fila ya unificada sólo completa datos vacíos.

#### Scenario: Tomador sin documento en el listado

- **WHEN** el cliente del listado no tiene documento y sus dos pólizas traen su nombre con «- » delante y documentos con dos dígitos intercambiados
- **THEN** las dos pólizas quedan en ese cliente, con su nombre limpio y sin documento
- **AND** el reporte dice que sus pólizas traen documentos distintos

#### Scenario: Homónimos

- **WHEN** la póliza trae una persona con el mismo nombre de un cliente pero otro documento válido
- **THEN** se crea otro cliente y el reporte lo anota

#### Scenario: Re-importar después de unificar

- **WHEN** se vuelve a importar tras unificar dos registros
- **THEN** no se crea ningún cliente y el que se conserva mantiene su documento
