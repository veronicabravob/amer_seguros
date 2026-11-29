# giros-aseguradoras Specification

## Purpose
Define lo que AMER debe girar a cada aseguradora por las primas que recibió (sin los pagos directos
ni los del sistema anterior), el registro y la anulación de los giros, el giro neto de comisión, el
saldo a favor por recibos anulados después de girar y el comprobante, en la página Cobros → Por
pagar a aseguradoras.

## Requirements

### Requirement: Saldo por girar a cada aseguradora

La pestaña Cobros → Por pagar a aseguradoras DEBE (MUST) mostrar, por cada aseguradora que haya
recibido dinero a través de AMER, el total recibido por AMER (neto de los reversos de recibos
anulados), lo ya girado, el saldo por girar (recibido − girado), el número de cuotas por girar y la
fecha del pago más antiguo por girar. El detalle de una aseguradora DEBE mostrar cada cuota con
saldo por girar con su póliza, cliente, cuota (`n/N`), recibos, recibido, girado y pendiente.

#### Scenario: Saldo de una aseguradora con pagos recibidos por AMER

- **WHEN** AMER recibió $ 100.000 y $ 50.000 de dos cuotas de pólizas de una aseguradora y aún no le ha girado nada
- **THEN** el resumen muestra para esa aseguradora recibido $ 150.000, girado $ 0, saldo $ 150.000 y 2 cuotas
- **AND** su detalle lista las dos cuotas con su póliza, su recibo y su pendiente

### Requirement: Los pagos que no recibió AMER no generan deuda

Los pagos recibidos por la aseguradora directamente y los pagos sin dato de quién los recibió
(incluido lo «Pagado en el sistema anterior» de la importación de cartera) NO DEBEN (MUST NOT)
sumar al saldo por girar ni aparecer en el detalle.

#### Scenario: Pago directo a la aseguradora

- **WHEN** el cliente pagó una cuota directamente a la aseguradora
- **THEN** esa cuota no aparece en el detalle de la aseguradora y el saldo por girar no cambia

#### Scenario: Pagado en el sistema anterior

- **WHEN** una póliza importada tiene un pago «Pagado en el sistema anterior» sin dato de quién lo recibió
- **THEN** ese pago no aparece en lo adeudado a la aseguradora

### Requirement: Registro de un giro

Con `giros.registrar`, el usuario DEBE (MUST) poder registrar un giro a una aseguradora
seleccionando cuotas (por todo su pendiente o por un valor parcial mayor que cero y no mayor que su
pendiente) o «Girar todo lo pendiente», con fecha (no posterior a hoy), medio y referencia
obligatoria. El giro recibe un consecutivo (`GA-000001`), cada peso girado queda atado a la
aplicación del pago que lo originó (nada se gira dos veces), el saldo por girar disminuye y cada
cuota muestra cuánto se ha girado. Registrar un giro queda en la bitácora.

#### Scenario: Giro parcial de una cuota seleccionada

- **WHEN** Cobros selecciona una cuota con $ 100.000 pendientes, cambia el valor a girar a $ 40.000 y registra el giro con su referencia
- **THEN** se abre el comprobante del giro con su consecutivo, la referencia y $ 40.000
- **AND** el detalle de la aseguradora muestra esa cuota con girado $ 40.000 y pendiente $ 60.000

#### Scenario: Girar todo lo pendiente

- **WHEN** Cobros usa «Girar todo lo pendiente» en el detalle de una aseguradora
- **THEN** el giro incluye todas las cuotas por girar, el saldo de la aseguradora queda en $ 0 y el detalle no tiene cuotas por girar

### Requirement: Giro neto de comisión

Cuando la aseguradora está marcada «Gira neto de comisión», el giro DEBE (MUST) descontar la
comisión neta de la agencia proporcional a lo girado de cada cuota (`comision_neta × girado /
total a pagar`, redondeada al peso): el valor del giro es primas − comisión. La comisión
descontada DEBE quedar registrada en el giro por cuota para contarse como comisión cobrada
(HU-036). Los valores de comisión sólo se muestran a quien tiene `comisiones.ver` (HU-020); los
demás perfiles ven el valor neto a girar sin las filas de comisión.

#### Scenario: Valor sugerido neto de comisión

- **WHEN** la administradora gira una cuota de $ 120.000 de una póliza de $ 1.200.000 con comisión neta de $ 100.000 a una aseguradora que gira neto
- **THEN** el modal muestra primas $ 120.000, comisión −$ 10.000 y valor del giro $ 110.000
- **AND** el comprobante registra la comisión descontada de esa cuota

### Requirement: Saldo a favor por recibos anulados después de girar

Si se anula un recibo cuyo dinero ya se giró, el reverso DEBE (MUST) quedar como saldo a favor de
AMER en la cuota y descontarse automáticamente del giro siguiente a esa aseguradora. Mientras el
saldo total de la aseguradora no sea mayor que cero no se puede registrar un giro.

#### Scenario: Saldo a favor descontado del giro siguiente

- **WHEN** una cuota de $ 80.000 ya se giró, se anula su recibo y luego AMER recibe $ 200.000 de otra cuota de la misma aseguradora
- **THEN** el detalle muestra la cuota anulada como saldo a favor de −$ 80.000 y el saldo de la aseguradora es $ 120.000
- **AND** el giro siguiente descuenta el saldo a favor y vale $ 120.000

### Requirement: Comprobante e historial de giros

La página DEBE (MUST) listar los giros registrados (consecutivo, fecha, aseguradora, medio,
referencia, valor, estado), filtrables por aseguradora, y cada giro DEBE tener un comprobante
imprimible sin el marco de la aplicación con la aseguradora, sus datos bancarios, las cuotas
giradas, las primas, la comisión descontada y el valor. Un giro anulado se imprime con la marca
«ANULADO».

#### Scenario: Impresión del comprobante

- **WHEN** el usuario abre un giro del historial y pulsa «Imprimir»
- **THEN** se abre la impresión del navegador y la hoja muestra el comprobante sin el menú ni los botones

### Requirement: Anulación de un giro

Con `giros.anular` (Administrador) un giro registrado DEBE (MUST) poder anularse con un motivo de
al menos 10 caracteres: queda Anulado, deja de contar como girado y sus cuotas vuelven a quedar
pendientes. Un giro anulado no se vuelve a anular. La anulación queda en la bitácora.

#### Scenario: Anular un giro registrado por error

- **WHEN** la administradora anula un giro con el motivo «Transferencia devuelta por el banco»
- **THEN** el comprobante muestra el giro Anulado con su motivo y el saldo de la aseguradora vuelve a incluir esas cuotas
