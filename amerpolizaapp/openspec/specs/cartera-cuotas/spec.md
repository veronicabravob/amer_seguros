# cartera-cuotas Specification

## Purpose
Define la cartera de cada póliza: su periodicidad de pago, el plan de cuotas con vencimientos y
valores, cómo se regenera sin tocar lo pagado, el estado de cada cuota, la aplicación de los pagos
y cómo se completan las pólizas importadas o anteriores.

## Requirements

### Requirement: Periodicidad de pago

Toda póliza DEBE (MUST) tener una periodicidad de pago: Única (contado), Anual, Semestral,
Trimestral, Bimestral o Mensual. El asistente de emisión DEBE pedirla en el paso de la prima (por
omisión Única) y la renovación DEBE heredar la de la póliza de origen salvo que se elija otra. El
detalle de la póliza DEBE mostrarla.

#### Scenario: Emisión con periodicidad mensual

- **WHEN** el asesor emite una póliza de 12 meses eligiendo la periodicidad "Mensual"
- **THEN** la póliza queda con periodicidad Mensual y forma de pago Fraccionado
- **AND** su cartera muestra 12 cuotas

### Requirement: Generación del plan de cuotas

Al emitir o renovar una póliza (también con documentos, HU-032) el sistema DEBE (MUST) generar su
plan de cuotas a partir del total a pagar, la periodicidad y la vigencia: Única genera una cuota;
las demás, una por periodo (meses de vigencia entre meses del periodo, redondeado, al menos una).
Cada cuota vence 30 días después del inicio de su periodo. Los valores DEBEN redondearse al peso
con redondeo a la mitad hacia arriba, el residuo DEBE ir en la última cuota y la suma de las
cuotas DEBE ser exactamente el total a pagar. Una póliza sin valor por cobrar no tiene cuotas.

#### Scenario: Total que no se divide exacto

- **WHEN** se emite una póliza Trimestral de 12 meses con total a pagar $ 1.000.001
- **THEN** se generan 4 cuotas de $ 250.000, $ 250.000, $ 250.000 y $ 250.001
- **AND** la primera vence 30 días después del inicio y cada una de las siguientes tres meses después de la anterior

### Requirement: Regeneración sin tocar lo pagado

Cuando cambia el total a pagar (anexo) o la periodicidad de una póliza, el sistema DEBE (MUST)
regenerar sólo las cuotas sin abonos y repartir lo pendiente en las fechas del nuevo plan. Las
cuotas pagadas o con abonos NO DEBEN borrarse ni perder lo pagado. Cambiar la periodicidad exige
poder editar la póliza y que no esté cancelada.

#### Scenario: Anexo que sube el total con una cuota pagada

- **WHEN** una póliza Mensual tiene su primera cuota pagada y un anexo sube el total a pagar
- **THEN** la primera cuota conserva su valor y su pago
- **AND** la diferencia se reparte en las cuotas pendientes y la suma de todas las cuotas es el nuevo total

### Requirement: Estado de la cuota

Cada cuota DEBE (MUST) mostrar su número sobre el total ("3/12"), vencimiento, valor, pagado,
saldo y un estado derivado contra la fecha de hoy: Pagada (sin saldo), Vencida (con saldo y
vencimiento anterior a hoy, con sus días de mora), Parcial (con abonos y sin vencer) o Pendiente.

#### Scenario: Cuota vencida con abono

- **WHEN** una cuota venció hace 10 días y tiene un abono menor que su valor
- **THEN** su estado es "Vencida" con 10 días de mora y su saldo es el valor menos el abono

### Requirement: Pago aplicado a cuotas

Cada pago DEBE (MUST) registrar quién lo recibió (AMER o la aseguradora directamente) y el medio
de pago (efectivo, transferencia, consignación, tarjeta, link de pago de la aseguradora u otro), y
DEBE aplicarse a las cuotas con saldo de la más antigua a la más nueva o, si se elige una cuota,
primero a esa y el resto a las más antiguas. El valor NO DEBE exceder el saldo de la póliza. Los
pagos registrados antes de esta regla quedan con quién recibió "Sin dato".

#### Scenario: Pago que cubre una cuota y abona la siguiente

- **WHEN** el usuario de Cobros registra un pago recibido por AMER en transferencia por más del valor de la primera cuota
- **THEN** la primera cuota queda Pagada y la segunda con el resto como abono
- **AND** el pago muestra "AMER · Transferencia" y las cuotas a las que se aplicó

### Requirement: Cartera en el detalle de la póliza

La pestaña "Cartera y cobro" del detalle DEBE (MUST) mostrar, a quien tiene `cobros.ver`, la
periodicidad, la tabla de cuotas con su estado, los totales (valor, pagado, saldo y saldo
vencido) y los pagos con quién los recibió y el medio, junto a la bitácora de gestiones.

#### Scenario: Consulta de la cartera

- **WHEN** un usuario con `cobros.ver` abre la pestaña "Cartera y cobro" de una póliza Mensual
- **THEN** ve las cuotas "1/12" a "12/12" con vencimiento, valor, pagado, saldo y estado
- **AND** ve los totales de la cartera

### Requirement: Importación y completado de la cartera

La importación DEBE (MUST) llevar la periodicidad del origen a la póliza y generar sus cuotas sin
inventar pagos: con estado de cartera "Pendiente por pagar" o "Sin pagos Asignados" todas las
cuotas quedan pendientes. Un comando DEBE completar las bases ya importadas o anteriores sin
reimportar: fija la periodicidad (la del origen o, si no hay, la de la forma de pago), genera las
cuotas que faltan y aplica los pagos existentes; por omisión sólo simula y es idempotente.

#### Scenario: Base importada antes de HU-033

- **WHEN** se corre el comando con `--aplicar` sobre una base con pólizas importadas sin cuotas
- **THEN** cada póliza toma la periodicidad de su fila de origen y queda con sus cuotas pendientes
- **AND** una segunda corrida no cambia nada
