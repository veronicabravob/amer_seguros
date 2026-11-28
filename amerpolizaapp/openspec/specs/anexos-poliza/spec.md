# anexos-poliza Specification

## Purpose
Define cómo se registran y consultan los anexos de una póliza en vigor: motivos válidos, consecutivo, fecha dentro de la vigencia, bloqueo de pólizas no vigentes y la nueva liquidación cuando el anexo cambia valores.

## Requirements

### Requirement: Registro de anexo

El usuario que puede editar una póliza en vigor DEBE (MUST) poder registrar un anexo con motivo,
fecha y descripción. El anexo DEBE recibir el siguiente consecutivo de la póliza (1, 2, 3…), nunca
cambiar el número de la póliza, aparecer en la pestaña "Anexos", aumentar su contador y dejar un
evento en la actividad de la póliza. Quien no puede editar la póliza recibe `403`.

#### Scenario: Anexo con motivo, fecha y descripción

- **WHEN** el asesor registra en su póliza vigente un anexo con motivo, fecha y descripción
- **THEN** el anexo aparece en la pestaña con el número 1, el contador pasa a 1 y la actividad muestra el anexo

### Requirement: Motivos válidos

El selector de motivo DEBE (MUST) ofrecer sólo los motivos activos marcados como "Creación de
anexo"; el API DEBE rechazar con `422` cualquier otro motivo.

#### Scenario: Selector limitado a motivos de anexo

- **WHEN** el asesor abre el selector de motivo del anexo
- **THEN** sólo aparecen los motivos con la marca "Creación de anexo" y no los de cancelación o no renovación

### Requirement: Anexo que modifica valores

Cuando el anexo cambia la prima neta o el valor asegurado, la póliza DEBE (MUST) mostrar los valores
actualizados con una liquidación nueva y conservar los anteriores en el anexo y en la actividad.

#### Scenario: Cambio de prima o valor asegurado

- **WHEN** el asesor registra un anexo que cambia la prima neta y el valor asegurado
- **THEN** el resumen muestra la nueva prima, el nuevo total y el nuevo valor asegurado, y la actividad conserva los valores anteriores

### Requirement: Póliza no vigente

Cuando la póliza está vencida, cancelada o renovada NO DEBE (MUST NOT) permitirse crear anexos: la
acción se muestra deshabilitada con el motivo y el API responde `409`.

#### Scenario: Póliza vencida o cancelada

- **WHEN** el asesor abre la pestaña Anexos de una póliza vencida y de otra cancelada
- **THEN** el botón de crear anexo está deshabilitado con la explicación y el API rechaza el anexo con `409`

### Requirement: Fecha fuera de la vigencia

La fecha del anexo DEBE (MUST) estar entre el inicio y el fin de la vigencia de la póliza; si no, el
sistema la rechaza con un mensaje en el campo.

#### Scenario: Fecha anterior al inicio o posterior al fin

- **WHEN** el asesor captura una fecha de anexo anterior al inicio de la vigencia
- **THEN** el sistema rechaza el anexo indicando que la fecha debe estar dentro de la vigencia
