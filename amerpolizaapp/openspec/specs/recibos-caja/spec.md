# recibos-caja Specification

## Purpose
Define el recibo de caja que AMER entrega por cada pago que recibe, su consecutivo por sede, su
impresión y su anulación, y el cuadre de caja diario de cada sede, en la página Cobros → Recibos y
caja.

## Requirements

### Requirement: Recibo de caja por pago recibido por AMER

Al registrar en la cartera un pago con «¿Quién recibió?» = AMER, el sistema DEBE (MUST) emitir un
recibo de caja con el siguiente consecutivo de la sede de quien registra (`RC<sede>-<consecutivo>`,
p. ej. `RC01-000042`, único y nunca reutilizado), con fecha, sede, cliente (tomador) y su
documento, la póliza con su aseguradora y ramo, las cuotas abonadas con su valor, el valor total,
el medio de pago y la referencia. Al terminar el registro, el modal de pago DEBE ofrecer abrir el
recibo. Emitir el recibo exige `cobros.registrar` y queda en la bitácora.

#### Scenario: Pago recibido por AMER emite su recibo

- **WHEN** el usuario de Cobros registra un pago de $ 150.000 en efectivo recibido por AMER
- **THEN** el modal muestra el recibo emitido con el siguiente consecutivo de su sede y el enlace «Ver e imprimir recibo»
- **AND** el recibo muestra el cliente, la póliza, las cuotas abonadas, el valor y el medio
- **AND** la bitácora de cobro de la póliza muestra el número del recibo junto al pago

### Requirement: Sin recibo para pagos directos a la aseguradora

Un pago recibido por la aseguradora directamente (o sin dato de quién lo recibió) NO DEBE (MUST
NOT) generar recibo ni entrar al cuadre de caja.

#### Scenario: Pago directo a la aseguradora

- **WHEN** el usuario de Cobros registra un pago con «¿Quién recibió?» = Aseguradora directo
- **THEN** el modal se cierra sin ofrecer recibo, el pago no tiene recibo y la caja en curso de la sede no cambia

### Requirement: Recibo imprimible

El detalle del recibo DEBE (MUST) poder imprimirse (o guardarse en PDF desde el navegador) sin el
marco de la aplicación ni los botones, con los datos de la sede emisora. Un recibo anulado DEBE
imprimirse con la marca «ANULADO» y su motivo. Lo puede consultar e imprimir quien tiene
`cobros.ver`.

#### Scenario: Impresión del recibo

- **WHEN** el usuario abre el detalle de un recibo y pulsa «Imprimir»
- **THEN** se abre la impresión del navegador con el recibo y, en la vista de impresión, no aparecen el menú lateral, la barra superior ni los botones

### Requirement: Listado de recibos

La página Cobros → Recibos y caja DEBE (MUST) listar, a quien tiene `cobros.ver`, los recibos del
más reciente al más antiguo con número, fecha, sede, cliente, pólizas, medio, valor, estado y
cuadre, paginados de a 25, con búsqueda por número de recibo, cliente, documento o póliza y
filtros por estado (Emitidos, Anulados), sede y rango de fechas. Pulsar una fila abre el recibo.
DEBE verse sin desplazamiento horizontal desde 1280 px.

#### Scenario: Búsqueda de un recibo

- **WHEN** el usuario busca en Recibos y caja el número de un recibo
- **THEN** sólo ve ese recibo y al pulsarlo abre su detalle

### Requirement: Cuadre de caja

Quien tiene `caja.cuadrar` DEBE (MUST) ver la caja en curso de una sede (estado Abierta): los
recibos aún no cuadrados, los totales por medio de pago (recibido, anulado y neto), las
anulaciones de recibos de cajas ya cerradas y el efectivo esperado. Al cerrarla indicando el
efectivo contado, el sistema DEBE calcular la diferencia (contado − esperado), exigir una
observación si hay diferencia, guardar el cuadre Cerrado con sus totales y asociarle los recibos y
anulaciones que tomó. Una sede cierra una caja por día; lo que se reciba después del cierre queda
para el cuadre siguiente. Una caja sin movimientos no se cierra.

#### Scenario: Cierre de caja con faltante

- **WHEN** la caja en curso de la sede tiene recibos por $ 200.000 en efectivo y $ 300.000 en transferencia y se cierra con $ 190.000 contados y una observación
- **THEN** el cuadre queda Cerrado con efectivo esperado $ 200.000, diferencia −$ 10.000 y los totales por medio
- **AND** los recibos quedan asociados al cuadre y la caja en curso queda sin recibos

### Requirement: Anulación de recibos

Quien tiene `caja.anular` DEBE (MUST) poder anular un recibo emitido indicando un motivo. El recibo
queda Anulado con su motivo, fecha y usuario; sus pagos NO DEBEN borrarse ni editarse: cada uno se
revierte con un pago de reverso de valor negativo aplicado a las mismas cuotas, de modo que las
cuotas recuperan su saldo y el saldo de la póliza aumenta en el valor del recibo. Si el recibo
aún no estaba cuadrado, deja de sumar en la caja en curso; si su cuadre ya estaba cerrado, la
anulación DEBE descontarse en el cuadre siguiente de la sede. Un recibo anulado no se vuelve a
anular. La anulación queda en la bitácora y en la actividad de la póliza.

#### Scenario: Anular un recibo de la caja en curso

- **WHEN** el Administrador anula con un motivo un recibo que aún no se ha cuadrado
- **THEN** el recibo queda Anulado con su motivo, las cuotas que abonó vuelven a tener saldo y la bitácora de cobro muestra el pago anulado y su reverso
- **AND** la caja en curso ya no suma ese recibo

#### Scenario: Anulación después del cierre de la caja

- **WHEN** se anula un recibo cuyo cuadre ya está cerrado
- **THEN** el cuadre cerrado no cambia y la caja en curso de la sede muestra la anulación pendiente restando su valor en su medio de pago
- **AND** al cerrar la caja siguiente la anulación queda asociada a ese cuadre
