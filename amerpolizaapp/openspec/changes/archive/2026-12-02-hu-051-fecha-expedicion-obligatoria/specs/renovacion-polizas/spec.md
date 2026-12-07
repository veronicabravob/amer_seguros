## ADDED Requirements

### Requirement: La renovación exige su fecha de expedición

La propuesta de renovación NO DEBE (MUST NOT) heredar ni proponer la fecha de expedición de la
póliza anterior. El asistente en modo renovación DEBE pedirla en el paso 4 como obligatoria y el
API de renovación DEBE responder `422` en `fecha_expedicion` cuando no llega; la póliza anterior
sigue Vigente.

#### Scenario: Renovación sin fecha de expedición

- **WHEN** el asesor renueva una póliza y confirma sin escribir la fecha de expedición (en el asistente o por el API)
- **THEN** el paso 4 llega con la fecha vacía, se muestra «La fecha de expedición es obligatoria» y el API responde `422` en `fecha_expedicion` sin renovar
- **AND** al escribirla, la renovación se emite con esa fecha
