# renovacion-polizas Specification

## Purpose
Define cómo se renueva una póliza a partir de la anterior: cuándo se puede, qué datos hereda, la
vigencia que se propone, el enlace entre las dos pólizas, el cierre de la anterior como Renovada y
el recálculo con los porcentajes vigentes.

## Requirements

### Requirement: Renovación con datos heredados

Al presionar "Renovar" en una póliza que se puede renovar, el sistema DEBE (MUST) abrir el asistente
de emisión precargado con el cliente, la aseguradora, el ramo, el riesgo y el vendedor de la póliza
anterior, y con la nueva vigencia propuesta desde el día siguiente al vencimiento y con la misma
duración en meses, que se puede ajustar. El número de la renovación es el que asigna la
aseguradora y se captura de nuevo. Sólo quien puede editar la póliza puede renovarla.

#### Scenario: Acción "Renovar" sobre una póliza vigente

- **WHEN** el asesor presiona "Renovar" en una póliza propia vigente
- **THEN** se abre el asistente con cliente, aseguradora, ramo, riesgo y vendedor heredados y la vigencia desde el día siguiente al vencimiento

### Requirement: Marca y enlace de renovación

Al confirmar la renovación, la nueva póliza DEBE (MUST) quedar marcada como renovación (etiqueta
RENOV) y enlazada a la póliza de origen; ambas DEBEN mostrar el enlace a la otra.

#### Scenario: Confirmación de la renovación

- **WHEN** el asesor confirma la renovación en el paso 4
- **THEN** se abre el detalle de la nueva póliza con la etiqueta RENOV y el enlace "Renovación de" a la póliza de origen

### Requirement: Cierre de la póliza anterior

Cuando la renovación se emite, la póliza anterior DEBE (MUST) quedar en estado Renovada, con el
evento en su actividad, y dejar de contarse entre las pólizas en vigor (sale de los chips Vigente,
Por vencer y Vencida y de la bandeja "Requiere tu atención").

#### Scenario: Emisión de la renovación

- **WHEN** se emite la renovación de una póliza
- **THEN** la póliza anterior queda Renovada, muestra "Renovada por" con el enlace a la nueva y ya no se puede volver a renovar

### Requirement: Póliza no renovable

Cuando la póliza está marcada como no renovable, tiene un motivo de no renovación, ya fue
renovada, no está vigente o venció hace más de 30 días, la acción "Renovar" NO DEBE (MUST NOT)
estar disponible y el sistema DEBE explicar por qué. El API DEBE rechazar la renovación con `409`.

#### Scenario: Marca de no renovable o motivo registrado

- **WHEN** el asesor abre una póliza marcada como no renovable y otra con un motivo de no renovación
- **THEN** la acción "Renovar" está deshabilitada en ambas con el motivo, y el API rechaza la renovación con `409`

### Requirement: Ajuste de prima al renovar

Cuando cambia la prima al renovar, la liquidación DEBE (MUST) recalcularse con los porcentajes
vigentes del ramo y la aseguradora, no con los congelados en la póliza de origen.

#### Scenario: Cambio de prima con recálculo

- **WHEN** el porcentaje de comisión del ramo cambió después de emitir la póliza original y se renueva con otra prima
- **THEN** la renovación liquida la nueva prima con el porcentaje vigente del ramo

### Requirement: La renovación exige su fecha de expedición

La propuesta de renovación NO DEBE (MUST NOT) heredar ni proponer la fecha de expedición de la
póliza anterior. El asistente en modo renovación DEBE pedirla en el paso 4 como obligatoria y el
API de renovación DEBE responder `422` en `fecha_expedicion` cuando no llega; la póliza anterior
sigue Vigente.

#### Scenario: Renovación sin fecha de expedición

- **WHEN** el asesor renueva una póliza y confirma sin escribir la fecha de expedición (en el asistente o por el API)
- **THEN** el paso 4 llega con la fecha vacía, se muestra «La fecha de expedición es obligatoria» y el API responde `422` en `fecha_expedicion` sin renovar
- **AND** al escribirla, la renovación se emite con esa fecha
