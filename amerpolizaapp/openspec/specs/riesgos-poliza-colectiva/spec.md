# riesgos-poliza-colectiva Specification

## Purpose
Registra cada riesgo de una póliza colectiva (un vehículo con su placa o una persona asegurada) con
su fecha de ingreso, asegurado, identificación y prima: en el asistente de emisión, donde la prima
de la póliza es la suma de sus riesgos, y después en la pestaña «Riesgos», donde se agregan, se
retiran con fecha, se les carga la tarjeta de propiedad, se descargan en Excel y pasan a la
renovación (HU-050).

## Requirements

### Requirement: Riesgos de la colectiva en el asistente

Con el tipo Colectiva, el paso 2 del asistente DEBE (MUST) permitir agregar, editar y quitar
riesgos con fecha de ingreso, placa (sólo en ramos de vehículos), nombre del asegurado, número de
identificación y prima neta, mostrando cuántos van y su total. Un ramo es de vehículos si su ramo
principal exige la tarjeta de propiedad o su nombre habla de autos, vehículos o motos; en él DEBE
haber al menos un riesgo. Con riesgos, la prima neta del paso 3 DEBE ser la suma de sus primas
(sólo lectura) y el número de asegurados su cantidad; el backend DEBE recalcular ambos al emitir
sin usar el total que envía la pantalla. En la colectiva la tarjeta de propiedad NO DEBE exigirse a
nivel de póliza al emitir.

#### Scenario: Colectiva de autos con tres riesgos

- **WHEN** el asesor crea una colectiva de un ramo de vehículos y agrega tres riesgos con placa y prima
- **THEN** el paso 3 muestra como prima neta la suma de las tres primas con «3 riesgos»
- **AND** la póliza se emite con esa prima, tres asegurados y sus tres riesgos activos

#### Scenario: Riesgo incompleto o repetido

- **WHEN** un riesgo no tiene placa (ramo de vehículos), repite la placa de otro, tiene prima cero o una fecha de ingreso fuera de la vigencia
- **THEN** el asistente no avanza y señala el campo de esa fila
- **AND** el API rechaza la emisión con `422` en `riesgos[i].<campo>`

#### Scenario: Colectiva de vehículos sin riesgos

- **WHEN** se intenta emitir una colectiva de un ramo de vehículos sin riesgos
- **THEN** el asistente pide agregar al menos un riesgo y el API responde `422` en `riesgos`

### Requirement: El borrador conserva los riesgos

El borrador del asistente DEBE (MUST) guardar los riesgos capturados y devolverlos al retomarlo.

#### Scenario: Retomar un borrador con riesgos

- **WHEN** el asesor agrega riesgos, sale del asistente y vuelve a entrar
- **THEN** al retomar el borrador los riesgos aparecen con sus datos

### Requirement: Pestaña Riesgos de la póliza colectiva

El detalle de una póliza colectiva DEBE (MUST) tener la pestaña «Riesgos» con el contador de
activos, los chips Activos, Retirados y Todos con su conteo, la búsqueda por placa, nombre o
identificación y, por riesgo, placa, asegurado, identificación, fechas de ingreso y retiro,
estado, prima y tarjeta de propiedad. Las pólizas que no son colectivas NO DEBEN mostrarla.

#### Scenario: Ver los riesgos de la póliza

- **WHEN** se abre la pestaña «Riesgos» de una colectiva con riesgos activos y retirados
- **THEN** el chip Activos lista sólo los activos, Retirados los retirados y Todos ambos, cada uno con su conteo
- **AND** buscar una placa deja sólo ese riesgo

### Requirement: Agregar y retirar riesgos después de emitir

Quien puede editar la póliza DEBE (MUST) poder agregar un riesgo a una colectiva Vigente con los
mismos datos y validaciones de la emisión (placa única entre los activos) y retirar un riesgo activo
con fecha de retiro (no anterior al ingreso y dentro de la vigencia) y observación opcional. El
riesgo retirado NO DEBE borrarse. Cada movimiento DEBE quedar en el historial de la póliza. Agregar
o retirar NO DEBE cambiar la prima de la póliza: la pestaña DEBE sugerir registrar un anexo. Sin
permiso de edición sobre la póliza el API DEBE responder `403`.

#### Scenario: Agregar un riesgo después de emitir

- **WHEN** el asesor agrega un riesgo con fecha de ingreso dentro de la vigencia
- **THEN** el riesgo aparece Activo, el contador de la pestaña sube y el historial registra el ingreso
- **AND** la prima de la póliza no cambia y se ofrece «Registrar anexo»

#### Scenario: Retirar un riesgo

- **WHEN** el asesor retira un riesgo activo indicando la fecha de retiro y una observación
- **THEN** el riesgo queda Retirado con su fecha de retiro, se ve en el chip Retirados y el historial registra el retiro

#### Scenario: Sin permiso de edición

- **WHEN** un usuario que no puede editar la póliza intenta agregar o retirar un riesgo
- **THEN** el API responde `403` y la pestaña no le muestra los botones

### Requirement: Tarjeta de propiedad por riesgo

Quien puede editar la póliza DEBE (MUST) poder cargar la tarjeta de propiedad de cada riesgo con
las mismas reglas de los archivos de la póliza; el archivo DEBE verse también en la pestaña
Archivos con el tipo «Tarjeta de propiedad» y el riesgo DEBE ofrecer su descarga.

#### Scenario: Cargar la tarjeta de una placa

- **WHEN** el asesor carga un PDF como tarjeta de propiedad de un riesgo
- **THEN** el riesgo muestra la tarjeta para descargar y la pestaña Archivos la lista como «Tarjeta de propiedad»

### Requirement: Descargar los riesgos

La pestaña DEBE (MUST) descargar en Excel los riesgos del filtro activo con las columnas placa,
asegurado, identificación, fecha de ingreso, fecha de retiro, estado, prima neta y si tiene
tarjeta.

#### Scenario: Descargar riesgos en Excel

- **WHEN** el asesor usa «Descargar riesgos» con el chip Todos
- **THEN** se descarga un archivo XLSX con una fila por riesgo, activos y retirados, y esas columnas

### Requirement: Renovar una colectiva con riesgos

La renovación de una colectiva DEBE (MUST) traer sus riesgos activos con fecha de ingreso igual al
inicio de la nueva vigencia, editables en el asistente, y copiar a los riesgos nuevos la tarjeta de
propiedad de cada placa.

#### Scenario: Renovar una colectiva con riesgos

- **WHEN** se renueva una colectiva con dos riesgos activos (uno con tarjeta) y uno retirado
- **THEN** el asistente trae los dos activos con la fecha de ingreso de la nueva vigencia
- **AND** la póliza renovada queda con esos dos riesgos y la tarjeta copiada
