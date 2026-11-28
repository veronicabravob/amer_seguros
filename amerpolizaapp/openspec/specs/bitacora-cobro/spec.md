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

La póliza DEBE (MUST) mostrar un estado de cobro derivado de sus gestiones y pagos: Pagada (sin
saldo), Pago comprometido (con la fecha comprometida, mientras no pase), En mora (la fecha
comprometida pasó sin saldar) o Pendiente.

#### Scenario: Resultado "Pago comprometido"

- **WHEN** el usuario de Cobros registra una gestión con resultado "Pago comprometido" y una fecha comprometida
- **THEN** la póliza muestra el estado de cobro "Pago comprometido" y la fecha comprometida

### Requirement: Registro de pago

El usuario con permiso de registrar cobros DEBE (MUST) poder registrar un pago con valor y fecha. El
saldo pendiente (total a pagar menos pagos) DEBE disminuir y el pago DEBE quedar en la actividad. El
valor del pago NO DEBE exceder el saldo pendiente.

#### Scenario: Pago con valor y fecha

- **WHEN** el usuario de Cobros registra un pago por una parte del saldo
- **THEN** el saldo pendiente disminuye en ese valor, el pago queda en la actividad y un pago mayor que el nuevo saldo se rechaza

### Requirement: Permisos de la bitácora

El asesor comercial DEBE (MUST) ver la bitácora de cobro en modo lectura, sin poder registrar
gestiones ni pagos; el API DEBE responderle `403` si lo intenta. Recepción no ve la bitácora.

#### Scenario: Asesor comercial en modo lectura

- **WHEN** un asesor comercial abre la pestaña "Bitácora de cobro" de una póliza
- **THEN** ve el estado, el saldo y las gestiones, no ve las acciones de registrar y el API rechaza su gestión con `403`

### Requirement: Próximo contacto en la bandeja

Cuando llega la fecha de próximo contacto de la última gestión y la póliza aún tiene saldo, la
póliza DEBE (MUST) quedar como cobro pendiente: así la muestra el detalle y así la entrega la
consulta que alimenta la bandeja "Requiere tu atención".

#### Scenario: Llega la fecha comprometida

- **WHEN** la fecha de próximo contacto de la última gestión es hoy y la póliza tiene saldo
- **THEN** la póliza figura como cobro pendiente ("Pendiente hoy") y deja de figurar cuando se salda

#### Scenario: Cobro pendiente en la bandeja del tablero

- **WHEN** un perfil con `cobros.ver` abre el tablero y una póliza de su cartera tiene un cobro pendiente
- **THEN** la bandeja "Requiere tu atención" muestra una fila "Cobro" en ámbar con el saldo, después de vencidas y por vencer, y "Recordar" abre la bitácora de cobro de la póliza; un perfil sin `cobros.ver` no recibe filas de cobro
