# siniestros Specification

## Purpose
Define cómo se registran los siniestros de una póliza y se cambia su estado con el catálogo de estados de siniestro, con trazabilidad de quién y cuándo y la advertencia por ocurrencia fuera de la vigencia.

## Requirements

### Requirement: Registro de siniestro

Quien puede editar la póliza DEBE (MUST) poder registrar un siniestro con fecha de ocurrencia,
descripción y valor reclamado. El siniestro DEBE quedar en el estado "Solicitado" del catálogo,
numerado consecutivamente en la póliza, aumentar el contador de la pestaña y dejar un evento en la
actividad. Un siniestro pertenece a una sola póliza.

#### Scenario: Siniestro con fecha, descripción y valor reclamado

- **WHEN** el asesor registra en su póliza un siniestro con fecha de ocurrencia dentro de la vigencia, descripción y valor reclamado
- **THEN** el siniestro aparece en la pestaña en estado "Solicitado" y el contador de Siniestros pasa a 1

### Requirement: Cambio de estado

Quien puede editar la póliza DEBE (MUST) poder cambiar el estado del siniestro a cualquier otro
estado activo del catálogo. El sistema DEBE registrar quién lo cambió y cuándo, y la etiqueta DEBE
tomar el color configurado del estado.

#### Scenario: Estado nuevo con autor, fecha y color del catálogo

- **WHEN** el asesor cambia el estado de un siniestro de "Solicitado" a "En proceso"
- **THEN** la etiqueta muestra "En proceso" con el color configurado en el catálogo y el siniestro muestra quién hizo el cambio y cuándo

### Requirement: Ocurrencia fuera de la vigencia

Cuando la fecha de ocurrencia está fuera de la vigencia de la póliza, el sistema DEBE (MUST)
advertirlo y exigir una confirmación explícita para registrar el siniestro; sin confirmación el API
responde `409`.

#### Scenario: Fecha fuera del periodo con confirmación explícita

- **WHEN** el asesor registra un siniestro con fecha de ocurrencia anterior al inicio de la vigencia
- **THEN** el sistema muestra la advertencia con la vigencia, no registra nada hasta que confirma, y al confirmar lo registra marcado "Fuera de la vigencia"

### Requirement: Número de radicado y observación de la gestión

Cada siniestro DEBE (MUST) tener un número de radicado (opcional, hasta 40 caracteres, que se puede
escribir al registrar) y una observación de la gestión (hasta 2000 caracteres). La pestaña
Siniestros DEBE mostrarlos en las columnas «N.º radicado» y «Observación» (la observación larga
recortada, con el texto completo disponible). Quien puede editar la póliza DEBE poder cambiarlos
desde la fila; cada cambio DEBE quedar con el valor anterior, el nuevo, quién y cuándo en el
historial de la gestión del siniestro y en la actividad de la póliza. Sin permiso de edición se
consultan pero no se cambian (el API responde `403`).

#### Scenario: Registrar con número de radicado

- **WHEN** el asesor registra un siniestro escribiendo el número de radicado
- **THEN** la fila muestra el radicado en la columna «N.º radicado» y la observación vacía

#### Scenario: Actualizar la gestión con su historial

- **WHEN** el asesor escribe una observación de la gestión y después la reescribe
- **THEN** la columna «Observación» muestra el texto nuevo y el historial de la gestión muestra ambos cambios con quién y cuándo, también en el historial de la póliza

#### Scenario: Sin permiso de edición

- **WHEN** un usuario de Cobros abre la gestión de un siniestro
- **THEN** ve el radicado, la observación y su historial sin poder cambiarlos, y el API responde `403` si lo intenta
