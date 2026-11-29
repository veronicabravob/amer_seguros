# comisiones-por-cobrar Specification

## Purpose
Define la comisión que cada aseguradora le debe a AMER por las primas ya pagadas: cuándo se causa
(al pagarse la cuota, proporcional a lo pagado), qué cuenta como cobrada (los pagos de comisiones
y lo retenido en los giros netos), el registro y la anulación de los pagos de comisiones y su
comprobante, en la página Cobros → Comisiones por cobrar.

## Requirements

### Requirement: Comisión causada al pagarse la cuota

La comisión neta de la agencia de una póliza (después de las retenciones de la aseguradora) DEBE
(MUST) causarse cuando se pagan sus cuotas, proporcional a lo pagado (`comisión neta × pagado /
total a pagar`, redondeada al peso, con el residuo en la última cuota pagada, de modo que la póliza
pagada causa exactamente su comisión neta), sin importar si el pago lo recibió AMER o la aseguradora
directamente. Los reversos de recibos anulados DEBEN restar lo causado. Los pagos sin dato de quién
los recibió (incluido lo «Pagado en el sistema anterior» de la importación de cartera) NO DEBEN
(MUST NOT) causar comisión por cobrar.

#### Scenario: Cuota pagada por la aseguradora directo

- **WHEN** el cliente paga directamente a la aseguradora la primera cuota de $ 100.000 de una póliza de $ 1.200.000 con comisión neta de $ 120.000
- **THEN** la aseguradora queda con $ 10.000 de comisión causada y por cobrar en esa cuota

#### Scenario: Pagado en el sistema anterior

- **WHEN** una póliza importada tiene un pago «Pagado en el sistema anterior» sin dato de quién lo recibió
- **THEN** ese pago no causa comisión por cobrar y la póliza no aparece en el detalle de la aseguradora

### Requirement: Comisiones por cobrar por aseguradora

Con `comisiones.cobrar`, la pestaña Cobros → Comisiones por cobrar DEBE (MUST) mostrar, por cada
aseguradora con comisión causada o cobrada, la comisión causada, la cobrada (indicando cuánto se
retuvo en giros netos), el saldo por cobrar (causada − cobrada), el número de cuotas por cobrar y la
fecha del pago más antiguo por cobrar. El detalle de una aseguradora DEBE mostrar cada póliza y
cuota con saldo, con lo pagado, la comisión causada (bruta, retenciones y neta), la cobrada y el
saldo por cobrar.

#### Scenario: Resumen y detalle de una aseguradora

- **WHEN** se pagaron cuotas de dos pólizas de una aseguradora que causan $ 10.000 y $ 5.000 de comisión y no se ha cobrado nada
- **THEN** el resumen muestra para esa aseguradora causada $ 15.000, cobrada $ 0, por cobrar $ 15.000 y 2 cuotas
- **AND** su detalle lista las dos cuotas con su póliza, su cliente y su saldo por cobrar

### Requirement: La comisión retenida en un giro neto cuenta como cobrada

La comisión que AMER descontó en un giro neto registrado (HU-035) DEBE (MUST) contarse
automáticamente como cobrada en las cuotas de ese giro, sin registrar un pago de comisiones. Si el
giro se anula, esa comisión DEBE volver a quedar por cobrar.

#### Scenario: Giro neto registrado y luego anulado

- **WHEN** AMER gira neto una cuota cuya comisión causada es $ 10.000
- **THEN** la cuota queda con cobrada $ 10.000 y por cobrar $ 0, y la aseguradora no la lista como pendiente
- **AND** al anular el giro la cuota vuelve a quedar con $ 10.000 por cobrar

### Requirement: Registro de un pago de comisiones

Con `comisiones.cobrar`, la administradora DEBE (MUST) poder registrar un pago de comisiones
recibido de una aseguradora seleccionando cuotas (por todo su saldo o por un valor parcial mayor
que cero y no mayor que su saldo) o «Registrar todo lo pendiente» (con un valor recibido menor que
el total se aplica de la cuota pagada hace más tiempo a la más reciente), con fecha (no posterior a
hoy), medio, referencia obligatoria, retenciones informadas y observación. El pago recibe un
consecutivo (`PC-000001`), el saldo por cobrar disminuye, cada cuota muestra cuánto se ha cobrado y
el registro queda en la bitácora.

#### Scenario: Pago parcial de una cuota seleccionada

- **WHEN** la administradora selecciona una cuota con $ 10.000 por cobrar, cambia el valor a $ 4.000 y registra el pago con su referencia
- **THEN** se abre el comprobante del pago con su consecutivo, la referencia y $ 4.000
- **AND** el detalle de la aseguradora muestra esa cuota con cobrada $ 4.000 y por cobrar $ 6.000

#### Scenario: Todo lo pendiente con un valor recibido menor

- **WHEN** la aseguradora tiene dos cuotas por cobrar de $ 10.000 (la más antigua) y $ 5.000 y la administradora registra todo lo pendiente con valor recibido $ 12.000
- **THEN** el pago cubre los $ 10.000 de la cuota más antigua y $ 2.000 de la otra, y quedan $ 3.000 por cobrar

### Requirement: Cobrado de más por recibos anulados

Si se anula un recibo después de cobrar la comisión de esa cuota, la cuota DEBE (MUST) quedar como
cobrado de más (saldo negativo) y descontarse automáticamente del pago de comisiones siguiente de
esa aseguradora. Mientras el saldo total de la aseguradora no sea mayor que cero no se puede
registrar un pago.

#### Scenario: Cobrado de más descontado del pago siguiente

- **WHEN** la comisión de $ 10.000 de una cuota ya se cobró, se anula su recibo y luego se causan $ 15.000 en otra póliza de la misma aseguradora
- **THEN** el detalle muestra la cuota anulada como cobrado de más de −$ 10.000 y el saldo por cobrar de la aseguradora es $ 5.000
- **AND** el pago siguiente de todo lo pendiente descuenta el cobrado de más y vale $ 5.000

### Requirement: Comprobante, historial y anulación de pagos de comisiones

La página DEBE (MUST) listar los pagos de comisiones registrados (consecutivo, fecha, aseguradora,
medio, referencia, valor, estado), filtrables por aseguradora, y cada pago DEBE tener un
comprobante imprimible sin el marco de la aplicación con la aseguradora, las cuotas cobradas, las
retenciones informadas y el valor. Con `comisiones.anular` un pago registrado DEBE poder anularse
con un motivo de al menos 10 caracteres: queda Anulado, deja de contar como cobrado y sus cuotas
vuelven a quedar por cobrar; un pago anulado no se vuelve a anular, se imprime con la marca
«ANULADO» y la anulación queda en la bitácora.

#### Scenario: Impresión del comprobante

- **WHEN** la administradora abre un pago del historial y pulsa «Imprimir»
- **THEN** se abre la impresión del navegador y la hoja muestra el comprobante sin el menú ni los botones

#### Scenario: Anular un pago registrado por error

- **WHEN** la administradora anula un pago de comisiones con el motivo «Consignación de otra agencia»
- **THEN** el comprobante muestra el pago Anulado con su motivo y el saldo por cobrar de la aseguradora vuelve a incluir esas cuotas
