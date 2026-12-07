# documentos-obligatorios Specification

## Purpose
Define qué documentos debe tener una póliza según su ramo principal, cómo se exigen al emitirla o
renovarla, cómo cuenta la cédula que ya está en la ficha del cliente y cómo se señalan las pólizas
existentes a las que les faltan documentos.

## Requirements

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

### Requirement: La emisión exige los documentos de la línea
Al crear una póliza cuyo ramo pertenece a una línea con documentos obligatorios, el sistema SHALL
exigir un archivo de cada tipo obligatorio que no esté ya satisfecho, validado con las reglas de
HU-028 (PDF, JPG, PNG, DOCX o XLSX de hasta 70 MB, validado por contenido). Si falta alguno o alguno es
inválido, SHALL responder 422 indicando el documento (`documento_poliza`,
`documento_tarjeta_propiedad` o `documento_cedula`), y no SHALL quedar ni la póliza ni ningún
archivo guardado. Si la emisión tiene éxito, cada documento SHALL quedar en el expediente de la
póliza con su tipo y en la actividad de la póliza. El asistente de emisión SHALL pedir estos
documentos antes de guardar y no SHALL permitir guardar sin ellos.

#### Scenario: Póliza de autos sin documentos
- **WHEN** se intenta emitir una póliza de Autos/Vehículos sin cargar la póliza, la tarjeta de propiedad ni la cédula
- **THEN** el sistema responde 422, el asistente marca los documentos faltantes y la póliza no se crea

#### Scenario: Póliza de autos con sus documentos
- **WHEN** se emite una póliza de Autos/Vehículos con la póliza, la tarjeta de propiedad y la cédula
- **THEN** la póliza se crea y su pestaña Archivos lista los tres documentos con su tipo

#### Scenario: Un documento inválido no deja nada guardado
- **WHEN** uno de los documentos no es un PDF, JPG, PNG, DOCX o XLSX válido
- **THEN** el sistema responde 422 en ese documento y no queda la póliza ni ningún archivo

#### Scenario: Línea sin documentos obligatorios
- **WHEN** se emite una póliza de una línea sin documentos obligatorios
- **THEN** la póliza se crea sin pedir documentos, también por el endpoint JSON

### Requirement: La cédula del cliente cumple el requisito
Si el tomador de la póliza tiene un archivo no eliminado con tipo de documento Cédula en su ficha
(HU-031) o en cualquiera de las pólizas en las que es tomador, el requisito de cédula SHALL darse
por cumplido: el asistente SHALL mostrar «Ya está en la ficha del cliente» o «Ya está en otra póliza
del cliente» en lugar de pedirla y el servidor no SHALL exigirla. Una cédula cargada con una póliza
SHALL guardarse en la póliza y, si la ficha del tomador no tiene cédula, también como copia en la
ficha. La copia y el original SHALL eliminarse por separado.

#### Scenario: Cédula ya registrada en el cliente
- **WHEN** se emite una póliza de Autos/Vehículos para un cliente que ya tiene su cédula en la ficha
- **THEN** el asistente indica «Ya está en la ficha del cliente» y basta con cargar la póliza y la tarjeta de propiedad

#### Scenario: Cédula entregada con otra póliza del mismo cliente
- **WHEN** se emite una póliza de Autos/Vehículos para un cliente cuya cédula sólo está en otra de sus pólizas
- **THEN** el asistente indica «Ya está en otra póliza del cliente» y la póliza se crea sin cargar la cédula

#### Scenario: La cédula cargada con la póliza queda en la ficha
- **WHEN** se emite una póliza cargando la cédula de un cliente que no tiene cédula en su ficha
- **THEN** la póliza tiene la cédula en sus archivos y la ficha del cliente tiene una copia

### Requirement: La renovación exige los documentos y hereda los del vehículo y el tomador
Renovar una póliza de una línea con documentos obligatorios SHALL exigir los mismos documentos.
La tarjeta de propiedad, la cédula y el contrato que tenga la póliza anterior (o la cédula de la
ficha del cliente) SHALL contar automáticamente; los de la póliza anterior SHALL copiarse a la
nueva, salvo la cédula cuando la ficha del tomador ya tiene la suya (HU-032 D5: la ficha tiene
prioridad y no se duplica; desde HU-057 la emisión deja la cédula en la ficha). El contrato de la
póliza anterior SHALL copiarse aunque la línea no lo exija, salvo que se cargue otro con la
renovación. El documento Póliza SHALL cargarse siempre con la renovación.

#### Scenario: Renovación con los documentos de la anterior
- **WHEN** se renueva una póliza de autos emitida con tarjeta de propiedad y cédula, cargando sólo la póliza nueva
- **THEN** la renovación se crea, su expediente tiene la póliza nueva y una copia de la tarjeta de propiedad, y la cédula cuenta desde la ficha del cliente

#### Scenario: Renovación sin la póliza nueva
- **WHEN** se renueva una póliza de autos sin cargar el documento Póliza
- **THEN** el sistema responde 422 en `documento_poliza` y no crea la renovación

#### Scenario: Renovación de cumplimiento con el mismo contrato
- **WHEN** se renueva una póliza que tiene su contrato sin cargar uno nuevo
- **THEN** la renovación lleva una copia del contrato, que cuenta como entregado si la línea lo exige

### Requirement: Indicador de documentos pendientes
Las pólizas existentes no SHALL bloquearse por documentos faltantes, ni cambiar su ramo o eliminar
uno de sus archivos SHALL impedirse. Una póliza cuya línea exige documentos que no tiene (sin
contar los eliminados, y contando la cédula del tomador que esté en su ficha o en cualquiera de sus
pólizas) SHALL mostrar «Documentos pendientes» en su detalle con la lista de los que faltan, y una
marca en su fila del listado de pólizas. El listado SHALL ofrecer un filtro que deje sólo las
pólizas con documentos pendientes.

#### Scenario: Póliza anterior sin documentos
- **WHEN** se abre una póliza de Autos/Vehículos registrada antes de esta funcionalidad y sin archivos
- **THEN** el detalle muestra «Documentos pendientes» con Póliza, Tarjeta de propiedad y Cédula

#### Scenario: Marca y filtro en el listado
- **WHEN** se filtra el listado de pólizas por «Documentos pendientes»
- **THEN** sólo aparecen pólizas con documentos pendientes, cada una con su marca

#### Scenario: Cargar el documento que faltaba
- **WHEN** se carga en la pestaña Archivos un documento del tipo que faltaba
- **THEN** ese documento deja de figurar como pendiente

#### Scenario: La cédula de otra póliza del cliente ya no es pendiente
- **WHEN** un cliente tiene dos pólizas de Autos/Vehículos y la cédula sólo está cargada en una
- **THEN** ninguna de las dos muestra la cédula en «Documentos pendientes» ni aparece por ella en el filtro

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

### Requirement: Contrato como documento adicional al emitir
El paso 4 del asistente SHALL permitir adjuntar el Contrato como documento adicional, opcional,
cuando la línea del ramo no lo exige; si lo exige, SHALL pedirse como obligatorio. Al emitir o
renovar, el contrato adjuntado SHALL validarse con las reglas de HU-028 y quedar en el expediente
de la póliza con su tipo y en su actividad. En una renovación, un contrato cargado reemplaza la
copia del de la póliza anterior.

#### Scenario: Contrato opcional al emitir
- **WHEN** se emite una póliza de una línea que no exige documentos adjuntando un contrato en el paso 4
- **THEN** la póliza se crea y su pestaña Archivos lista el contrato con el tipo Contrato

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

### Requirement: Completar las fichas con las cédulas de las pólizas
El sistema SHALL ofrecer un comando de administración que, para cada cliente sin cédula en su ficha
que tiene una cédula no eliminada en alguna de sus pólizas, copie la más reciente a su ficha. Por
omisión SHALL sólo simular e informar cuántas copiaría; SHALL escribir únicamente con `--aplicar`.

#### Scenario: Simulación por omisión
- **WHEN** se ejecuta el comando sin `--aplicar`
- **THEN** informa cuántos clientes recibirían la copia y no crea ningún archivo

#### Scenario: Aplicar
- **WHEN** se ejecuta el comando con `--aplicar`
- **THEN** cada cliente sin cédula en la ficha que la tiene en una póliza queda con una copia en su ficha y otra ejecución no copia nada más
