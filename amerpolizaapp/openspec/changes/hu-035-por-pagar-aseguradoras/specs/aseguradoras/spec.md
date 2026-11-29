## ADDED Requirements

### Requirement: Opción de girar neto de comisión

El formulario de la aseguradora DEBE (MUST) permitir marcar «Gira neto de comisión» (por omisión
desmarcado) cuando la aseguradora deja que AMER descuente su comisión al girarle las primas
(HU-035). El valor se guarda con la aseguradora, la edición queda en la bitácora y una edición que
no envía la opción NO DEBE cambiarla.

#### Scenario: Marcar una aseguradora para girar neto

- **WHEN** la administradora activa «Gira neto de comisión» en una aseguradora y guarda
- **THEN** al volver a abrirla la opción sigue activa y Por pagar a aseguradoras la muestra como «Gira neto»
