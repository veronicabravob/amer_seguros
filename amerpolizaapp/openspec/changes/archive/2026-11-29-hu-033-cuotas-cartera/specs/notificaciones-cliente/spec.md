## ADDED Requirements

### Requirement: Aviso de cobro por vencer

Cuando la agencia configura una ventana de aviso de cobro (días antes del vencimiento; vacía por
omisión, sin avisos), el proceso diario DEBE (MUST) enviar al tomador un aviso por cada cuota con
saldo de una póliza no cancelada que entra en la ventana, con la misma autorización de datos,
preferencia "cobros por vencer", registro sin duplicados, reintentos y actividad que el aviso de
vencimiento. El aviso NO DEBE incluir valores ni datos de otras personas.

#### Scenario: Cuota que vence dentro de la ventana

- **WHEN** la ventana de cobro es de 5 días y una cuota con saldo de un cliente con autorización y aviso de cobros activo vence en 3 días
- **THEN** el proceso diario le envía el aviso "cobro por vencer" con el número de la cuota y la póliza
- **AND** una segunda corrida el mismo día no lo repite
