## MODIFIED Requirements

### Requirement: Próximo contacto en la bandeja

Cuando llega la fecha de próximo contacto de la última gestión y la póliza aún tiene saldo, la
póliza DEBE (MUST) quedar como cobro pendiente: así la muestra el detalle y así la cuenta el
resumen «Para hoy» del tablero como compromiso de cobro. Las cuotas vencidas de las pólizas no
canceladas DEBEN contarse en «Para hoy» para quien registra cobros (`cobros.registrar`).

#### Scenario: Llega la fecha comprometida

- **WHEN** la fecha de próximo contacto de la última gestión es hoy y la póliza tiene saldo
- **THEN** la póliza figura como cobro pendiente ("Pendiente hoy") y deja de figurar cuando se salda

#### Scenario: Cobro pendiente en la bandeja del tablero

- **WHEN** un perfil con `cobros.ver` abre el tablero y una póliza de su cartera tiene un cobro pendiente
- **THEN** «Para hoy» muestra el compromiso con el número de la póliza y el saldo, y al abrirlo lleva a la bitácora de cobro de la póliza; un perfil sin `cobros.ver` no recibe compromisos de cobro

#### Scenario: Cuotas vencidas en la bandeja de Cobros

- **WHEN** un usuario de Cobros abre el tablero y una póliza vigente tiene una cuota vencida
- **THEN** «Para hoy» cuenta esa cuota vencida con su saldo y lleva a Por cobrar filtrado por vencidas
- **AND** el asesor comercial de la póliza no recibe ese conteo
