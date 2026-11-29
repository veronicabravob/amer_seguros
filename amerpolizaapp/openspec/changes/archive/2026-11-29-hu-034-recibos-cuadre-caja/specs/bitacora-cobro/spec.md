## MODIFIED Requirements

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
