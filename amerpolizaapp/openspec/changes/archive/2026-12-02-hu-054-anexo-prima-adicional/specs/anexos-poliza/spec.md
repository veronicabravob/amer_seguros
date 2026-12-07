## MODIFIED Requirements

### Requirement: Anexo que modifica valores

La prima neta que se digita en el anexo DEBE (MUST) ser un valor **adicional** a la póliza: el
anexo se liquida por sí mismo con los porcentajes congelados de la póliza (IVA y comisión, sin
gastos de expedición) y la póliza suma esos valores a los suyos. El resumen de la póliza DEBE
mostrar la prima inicial, el neto de los anexos y la prima total; la tabla de anexos, la prima de
cada anexo con signo. El valor asegurado del anexo sigue siendo un reemplazo. Los valores
anteriores de la póliza se conservan en el anexo y en la actividad.

#### Scenario: Cambio de prima o valor asegurado

- **WHEN** el asesor registra en una póliza con prima neta `$ 50.000` un anexo de cobro adicional con prima neta `$ 380.000` y un nuevo valor asegurado
- **THEN** el resumen muestra «Prima inicial» `$ 50.000`, «Anexos (+/−)» `+$ 380.000`, «Prima total» `$ 430.000` y el nuevo valor asegurado
- **AND** la tabla de anexos muestra la prima del anexo y la actividad conserva los valores anteriores

### Requirement: Fecha fuera de la vigencia

El anexo DEBE (MUST) llevar fecha de expedición y fecha de inicio. La fecha de inicio DEBE estar
entre el inicio y el fin de la vigencia de la póliza; la de expedición no puede ser posterior a la
de inicio ni anterior a la expedición de la póliza; ambas entre los años 1900 y 2100. Si no, el
sistema rechaza el anexo con un mensaje en el campo.

#### Scenario: Fecha anterior al inicio o posterior al fin

- **WHEN** el asesor captura una fecha de inicio del anexo anterior al inicio de la vigencia, o una fecha de expedición posterior a la de inicio
- **THEN** el sistema rechaza el anexo indicando en cada campo la regla que no cumple

## ADDED Requirements

### Requirement: Devolución en el anexo

El anexo DEBE (MUST) permitir elegir el tipo de movimiento «Cobro adicional» (por omisión) o
«Devolución» (exclusión o retiro). En una devolución la prima del anexo, su IVA, su total y su
comisión se guardan en negativo y la póliza los resta. Una devolución que deje la prima neta de la
póliza en cero o menos se rechaza en el campo de la prima.

#### Scenario: Retiro con devolución de prima

- **WHEN** el asesor registra un anexo de «Devolución» de `$ 100.000` en una póliza con prima neta `$ 1.000.000`
- **THEN** el anexo muestra `−$ 100.000` y la póliza queda con prima neta total `$ 900.000`
- **AND** una devolución de `$ 1.000.000` o más se rechaza en el campo de la prima
