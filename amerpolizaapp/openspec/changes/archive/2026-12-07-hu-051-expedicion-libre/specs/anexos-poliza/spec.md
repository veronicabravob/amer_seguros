## MODIFIED Requirements

### Requirement: Fecha fuera de la vigencia

El anexo DEBE (MUST) llevar fecha de expedición y fecha de inicio. La fecha de inicio DEBE estar
entre el inicio y el fin de la vigencia de la póliza; la de expedición es libre frente al inicio
del anexo y a la expedición de la póliza (HU-051, ajuste del 06-dic); ambas entre los años 1900 y
2100. Si no, el sistema rechaza el anexo con un mensaje en el campo.

#### Scenario: Fecha anterior al inicio o posterior al fin

- **WHEN** el asesor captura una fecha de inicio del anexo anterior al inicio de la vigencia
- **THEN** el sistema rechaza el anexo indicando en el campo la regla que no cumple
- **AND** al corregir el inicio, el anexo se registra aunque su expedición sea posterior a su inicio
