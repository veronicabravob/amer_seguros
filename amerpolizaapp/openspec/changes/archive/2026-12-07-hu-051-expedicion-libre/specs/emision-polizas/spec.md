## MODIFIED Requirements

### Requirement: Vigencia coherente

La fecha de fin DEBE (MUST) ser posterior a la de inicio (vigencia mínima de un día). La fecha de
expedición es libre frente al inicio: puede ser anterior, igual o posterior (HU-051, ajuste del
06-dic).

#### Scenario: Fecha de fin anterior o igual al inicio

- **WHEN** el asesor captura una fecha de fin anterior o igual a la de inicio
- **THEN** el sistema rechaza la fecha con "La fecha de fin debe ser posterior al inicio"

### Requirement: Fecha de expedición obligatoria

El paso 4 del asistente DEBE (MUST) pedir la «Fecha de expedición» como obligatoria (marcada con
asterisco) y sin valor propuesto. Sin ella NO DEBE crear la póliza y DEBE mostrar «La fecha de
expedición es obligatoria». El API de emisión DEBE responder `422` en `fecha_expedicion` con el
mismo mensaje cuando no llega, y `422` cuando su año está fuera de 1900–2100. La fecha de
expedición PUEDE ser posterior al inicio de la vigencia (la aseguradora expide una póliza cuya
vigencia ya empezó). La importación de cartera y los datos anteriores conservan su comportamiento
(la que falte se completa con inicio − 8 días).

#### Scenario: Paso 4 sin fecha de expedición

- **WHEN** el asesor llega al paso 4 y confirma sin escribir la fecha de expedición
- **THEN** el campo está vacío y marcado como obligatorio, el asistente muestra «La fecha de expedición es obligatoria» y no crea la póliza
- **AND** al escribir la fecha y confirmar, la póliza se crea con esa fecha de expedición

#### Scenario: API sin fecha de expedición

- **WHEN** se emite una póliza por el API sin `fecha_expedicion`
- **THEN** el API responde `422` en `fecha_expedicion` con «La fecha de expedición es obligatoria» y no crea la póliza

#### Scenario: Expedición posterior al inicio

- **WHEN** el asesor captura una fecha de inicio del 30 de noviembre y una de expedición del 5 de diciembre
- **THEN** el asistente y el API aceptan la póliza y la guardan con esa fecha de expedición
