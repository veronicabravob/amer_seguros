## ADDED Requirements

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
