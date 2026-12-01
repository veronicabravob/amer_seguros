## MODIFIED Requirements

### Requirement: Documentos obligatorios configurables por ramo principal
Cada ramo principal SHALL tener un conjunto, posiblemente vacío, de tipos de documento
obligatorios tomados de la lista fija Póliza, Tarjeta de propiedad, Cédula y Contrato. Sólo quien
tiene `ramos.gestionar` SHALL poder cambiarlo, desde Configuración → Ramos principales; el listado
de ramos principales SHALL mostrar los documentos de cada línea. Un valor fuera de la lista SHALL
rechazarse con 422. Al instalar la funcionalidad, la línea Autos/Vehículos (reconocida sin
distinguir mayúsculas, acentos ni separadores) SHALL quedar con Póliza, Tarjeta de propiedad y
Cédula y las demás sin ninguno; si la línea no existe, la instalación SHALL completarse sin error.
Después, la línea Cumplimiento (reconocida igual) SHALL quedar además exigiendo el Contrato,
conservando sus demás documentos, sin repetirlo si ya lo tenía y sin error si la línea no existe;
la reversa SHALL quitar sólo el Contrato.

#### Scenario: El administrador configura los documentos de una línea
- **WHEN** un usuario con `ramos.gestionar` marca Póliza y Tarjeta de propiedad en una línea y guarda
- **THEN** la línea queda con esos dos documentos obligatorios y el listado los muestra

#### Scenario: Una línea exige el contrato
- **WHEN** un usuario con `ramos.gestionar` marca Contrato en la línea Cumplimiento y guarda
- **THEN** emitir una póliza de esa línea sin contrato responde 422 en `documento_contrato`

#### Scenario: Tipo de documento desconocido
- **WHEN** se envía un documento obligatorio que no está en la lista fija
- **THEN** el sistema responde 422 y la línea no cambia

#### Scenario: Autos/Vehículos viene configurada
- **WHEN** se instala la funcionalidad en una base con la línea Autos/Vehículos
- **THEN** esa línea exige Póliza, Tarjeta de propiedad y Cédula y las demás no exigen ninguno

#### Scenario: Cumplimiento exige el contrato al instalar
- **WHEN** se instala en una base con la línea Cumplimiento que exige la Póliza
- **THEN** la línea exige la Póliza y el Contrato, y volver a instalar no lo repite

### Requirement: La renovación exige los documentos y hereda los del vehículo y el tomador
Renovar una póliza de una línea con documentos obligatorios SHALL exigir los mismos documentos.
La tarjeta de propiedad, la cédula y el contrato que tenga la póliza anterior (o la cédula de la
ficha del cliente) SHALL contar automáticamente; los de la póliza anterior SHALL copiarse a la
nueva. El contrato de la póliza anterior SHALL copiarse aunque la línea no lo exija, salvo que se
cargue otro con la renovación. El documento Póliza SHALL cargarse siempre con la renovación.

#### Scenario: Renovación con los documentos de la anterior
- **WHEN** se renueva una póliza de autos que tiene tarjeta de propiedad y cédula, cargando sólo la póliza nueva
- **THEN** la renovación se crea y su expediente tiene la póliza nueva y copias de la tarjeta de propiedad y la cédula

#### Scenario: Renovación sin la póliza nueva
- **WHEN** se renueva una póliza de autos sin cargar el documento Póliza
- **THEN** el sistema responde 422 en `documento_poliza` y no crea la renovación

#### Scenario: Renovación de cumplimiento con el mismo contrato
- **WHEN** se renueva una póliza que tiene su contrato sin cargar uno nuevo
- **THEN** la renovación lleva una copia del contrato, que cuenta como entregado si la línea lo exige

### Requirement: Contrato como documento adicional al emitir
El paso 4 del asistente SHALL permitir adjuntar el Contrato como documento adicional, opcional,
cuando la línea del ramo no lo exige; si lo exige, SHALL pedirse como obligatorio. Al emitir o
renovar, el contrato adjuntado SHALL validarse con las reglas de HU-028 y quedar en el expediente
de la póliza con su tipo y en su actividad. En una renovación, un contrato cargado reemplaza la
copia del de la póliza anterior.

#### Scenario: Contrato opcional al emitir
- **WHEN** se emite una póliza de una línea que no exige documentos adjuntando un contrato en el paso 4
- **THEN** la póliza se crea y su pestaña Archivos lista el contrato con el tipo Contrato
