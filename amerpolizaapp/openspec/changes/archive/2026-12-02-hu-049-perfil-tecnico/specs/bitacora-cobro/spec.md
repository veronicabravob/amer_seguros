## MODIFIED Requirements

### Requirement: Permisos de la bitácora

El asesor comercial DEBE (MUST) ver la cartera y la bitácora de cobro en modo lectura, sin poder
registrar gestiones ni pagos; el API DEBE responderle `403` si lo intenta. Cobros y el Técnico
(HU-049) las ven y registran gestiones y pagos.

#### Scenario: Asesor comercial en modo lectura

- **WHEN** un asesor comercial abre la pestaña "Cartera y cobro" de una póliza
- **THEN** ve el estado, el saldo, las cuotas y las gestiones, no ve las acciones de registrar y el API rechaza su gestión con `403`
