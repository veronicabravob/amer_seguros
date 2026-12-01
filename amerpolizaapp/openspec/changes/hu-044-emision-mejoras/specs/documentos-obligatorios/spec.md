## MODIFIED Requirements

### Requirement: Documentos obligatorios configurables por ramo principal
Cada ramo principal SHALL tener un conjunto, posiblemente vacío, de tipos de documento
obligatorios tomados de la lista fija Póliza, Tarjeta de propiedad, Cédula y Contrato. Sólo quien
tiene `ramos.gestionar` SHALL poder cambiarlo, desde Configuración → Ramos principales; el listado
de ramos principales SHALL mostrar los documentos de cada línea. Un valor fuera de la lista SHALL
rechazarse con 422. Al instalar la funcionalidad, la línea Autos/Vehículos (reconocida sin
distinguir mayúsculas, acentos ni separadores) SHALL quedar con Póliza, Tarjeta de propiedad y
Cédula y las demás sin ninguno; si la línea no existe, la instalación SHALL completarse sin error.
Agregar el Contrato a la lista no SHALL cambiar lo que exige ninguna línea ya configurada.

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

### Requirement: Tipo de documento al importar archivos del sistema anterior
La importación de archivos de pólizas SHALL deducir el tipo por el nombre del archivo: Póliza si
el nombre sin extensión es el número de la póliza, Tarjeta de propiedad si contiene «tarjeta» o
«propiedad», Cédula si contiene «cedula», Contrato si contiene «contrato» (sin distinguir
mayúsculas ni acentos) y Otro en los demás casos. Al volver a correr, un archivo ya adjunto (misma
huella SHA-256) cuyo tipo esté vacío SHALL recibir el tipo deducido, sin duplicarse.

#### Scenario: Tipos deducidos al importar
- **WHEN** se importan para una póliza los archivos `<número>.pdf`, `tarjeta_propiedad.pdf`, `cedula.pdf` y `Contrato de obra.pdf`
- **THEN** quedan con los tipos Póliza, Tarjeta de propiedad, Cédula y Contrato

#### Scenario: Reimportar completa los tipos vacíos
- **WHEN** se vuelve a importar un lote cuyos archivos ya estaban adjuntos sin tipo
- **THEN** los archivos reciben su tipo y no se crea ningún archivo nuevo

## ADDED Requirements

### Requirement: Contrato como documento adicional al emitir
El paso 4 del asistente SHALL permitir adjuntar el Contrato como documento adicional, opcional,
cuando la línea del ramo no lo exige; si lo exige, SHALL pedirse como obligatorio. Al emitir o
renovar, el contrato adjuntado SHALL validarse con las reglas de HU-028 y quedar en el expediente
de la póliza con su tipo y en su actividad. Una renovación NO SHALL copiar el contrato de la póliza
anterior.

#### Scenario: Contrato opcional al emitir
- **WHEN** se emite una póliza de una línea que no exige documentos adjuntando un contrato en el paso 4
- **THEN** la póliza se crea y su pestaña Archivos lista el contrato con el tipo Contrato
