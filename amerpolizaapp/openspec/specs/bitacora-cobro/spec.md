# bitacora-cobro Specification

## Purpose
Define la bitácora de cobro de una póliza: gestiones inmutables por canal y resultado, estado de cobro y saldo derivados, registro de pagos con tope, permisos de lectura y registro, y los cobros pendientes por próximo contacto.

## Requirements

### Requirement: Registro de gestión

El usuario con permiso de registrar cobros DEBE (MUST) poder registrar una gestión con canal
(llamada, WhatsApp, correo o visita), resultado, observación y fecha de próximo contacto. La
gestión DEBE aparecer en la bitácora, ordenada de la más reciente a la más antigua, y quedar en la
actividad de la póliza. Una gestión registrada NO DEBE poder editarse ni borrarse: se corrige con
otra.

#### Scenario: Gestión con canal, resultado y próximo contacto

- **WHEN** el usuario de Cobros registra una gestión por WhatsApp con resultado "Volver a llamar", una observación y la fecha de próximo contacto
- **THEN** la gestión aparece de primera en la bitácora con su canal, resultado, observación, autor y fecha

### Requirement: Estado de cobro de la póliza

La póliza DEBE (MUST) mostrar un estado de cobro derivado de sus gestiones, pagos y cuotas: Pagada
(sin saldo), Pago comprometido (con la fecha comprometida, mientras no pase), En mora (la fecha
comprometida pasó sin saldar o alguna cuota está vencida) o Pendiente. DEBE mostrar además
cuántas cuotas están vencidas y su saldo vencido.

#### Scenario: Resultado "Pago comprometido"

- **WHEN** el usuario de Cobros registra una gestión con resultado "Pago comprometido" y una fecha comprometida
- **THEN** la póliza muestra el estado de cobro "Pago comprometido" y la fecha comprometida

#### Scenario: Cuota vencida sin compromiso

- **WHEN** una póliza tiene una cuota con saldo cuyo vencimiento ya pasó y no hay un pago comprometido vigente
- **THEN** su estado de cobro es "En mora" y muestra una cuota vencida con su saldo vencido

### Requirement: Registro de pago

El usuario con permiso de registrar cobros DEBE (MUST) poder registrar un pago con valor, fecha,
quién lo recibió (AMER o la aseguradora directamente) y medio de pago. El pago DEBE aplicarse a
las cuotas de la póliza (capacidad `cartera-cuotas`), el saldo pendiente (suma de los saldos de
las cuotas) DEBE disminuir y el pago DEBE quedar en la actividad. El valor del pago NO DEBE
exceder el saldo pendiente. Un pago recibido por AMER DEBE emitir su recibo de caja (capacidad
`recibos-caja`) y la bitácora DEBE mostrar el número del recibo; un pago anulado con su recibo DEBE
mostrarse como «Anulado» junto a su reverso, sin desaparecer de la bitácora.

#### Scenario: Pago con valor y fecha

- **WHEN** el usuario de Cobros registra un pago por una parte del saldo
- **THEN** el saldo pendiente disminuye en ese valor, el pago queda en la actividad y un pago mayor que el nuevo saldo se rechaza

### Requirement: Permisos de la bitácora

El asesor comercial DEBE (MUST) ver la cartera y la bitácora de cobro en modo lectura, sin poder
registrar gestiones ni pagos; el API DEBE responderle `403` si lo intenta. Recepción no la ve.

#### Scenario: Asesor comercial en modo lectura

- **WHEN** un asesor comercial abre la pestaña "Cartera y cobro" de una póliza
- **THEN** ve el estado, el saldo, las cuotas y las gestiones, no ve las acciones de registrar y el API rechaza su gestión con `403`

### Requirement: Próximo contacto en la bandeja

Cuando llega la fecha de próximo contacto de la última gestión y la póliza aún tiene saldo, la
póliza DEBE (MUST) quedar como cobro pendiente: así la muestra el detalle y así la entrega la
consulta que alimenta la bandeja "Requiere tu atención". Una póliza no cancelada con cuotas
vencidas DEBE quedar también como cobro pendiente en la bandeja de quien registra cobros
(`cobros.registrar`).

#### Scenario: Llega la fecha comprometida

- **WHEN** la fecha de próximo contacto de la última gestión es hoy y la póliza tiene saldo
- **THEN** la póliza figura como cobro pendiente ("Pendiente hoy") y deja de figurar cuando se salda

#### Scenario: Cobro pendiente en la bandeja del tablero

- **WHEN** un perfil con `cobros.ver` abre el tablero y una póliza de su cartera tiene un cobro pendiente
- **THEN** la bandeja "Requiere tu atención" muestra una fila "Cobro" en ámbar con el saldo, después de vencidas y por vencer, y "Recordar" abre la bitácora de cobro de la póliza; un perfil sin `cobros.ver` no recibe filas de cobro

#### Scenario: Cuotas vencidas en la bandeja de Cobros

- **WHEN** un usuario de Cobros abre el tablero y una póliza vigente tiene una cuota vencida sin gestión pendiente
- **THEN** la bandeja muestra una fila "Cobro" con las cuotas vencidas y el saldo de esa póliza
- **AND** el asesor comercial de la póliza no recibe esa fila en su bandeja
