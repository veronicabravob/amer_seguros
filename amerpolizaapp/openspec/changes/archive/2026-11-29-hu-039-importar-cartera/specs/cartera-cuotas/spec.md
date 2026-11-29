## ADDED Requirements

### Requirement: Cartera por cobrar del sistema anterior

Un comando DEBE (MUST) dejar la cartera igual al listado «Por cobrar» exportado por el sistema
anterior. Por omisión sólo simula e imprime un resumen; con `--aplicar` guarda todo en una
transacción. Cada fila cruza con una póliza importada por número. En las pólizas del listado el
plan queda de `N` cuotas (`NUMERO DE PAGO n/N`), cada cuota listada debe su saldo pendiente y
vence en su fecha límite, y las demás quedan pagadas en el sistema anterior. Las pólizas
importadas que no están en el listado quedan pagadas en el sistema anterior. Lo pagado en el
sistema anterior DEBE registrarse como un pago por póliza con quién recibió «Sin dato» aplicado a
sus cuotas, que no genera recibos, deuda con la aseguradora ni comisiones. Las pólizas creadas en
la aplicación y los pagos registrados en ella NO DEBEN modificarse. Los datos que no se pueden
usar y los totales que difieren se reportan sin cambiar la prima. Una segunda corrida no cambia
nada y un listado más nuevo reconcilia la cartera. Cada fila deja su procedencia y cada póliza que
cambia, un evento «(importado del sistema anterior)» en su actividad.

#### Scenario: Póliza del listado

- **WHEN** se aplica un listado con las cuotas 11/12 y 12/12 de una póliza mensual importada
- **THEN** la póliza tiene 12 cuotas: la 11 y la 12 deben su saldo y vencen en su fecha límite
- **AND** las cuotas 1 a 10 quedan pagadas con un pago «Sin dato» del sistema anterior

#### Scenario: Plan del origen distinto

- **WHEN** el listado trae 1/2 y 2/2 de una póliza anual de 12 meses
- **THEN** la póliza queda Semestral con 2 cuotas según el listado

#### Scenario: Póliza importada que no está en el listado

- **WHEN** se aplica el listado
- **THEN** la póliza importada que no aparece queda sin saldo, pagada en el sistema anterior
- **AND** una póliza creada en la aplicación conserva sus cuotas pendientes

#### Scenario: Simulación e idempotencia

- **WHEN** se corre sin `--aplicar`
- **THEN** imprime el resumen y Por cobrar antes y después sin guardar nada
- **AND** una segunda corrida con `--aplicar` del mismo listado no cambia nada

#### Scenario: Listado más nuevo

- **WHEN** se aplica un listado donde una póliza ya no aparece y otra aparece
- **THEN** la que salió queda pagada y la que entró vuelve a deber sus cuotas listadas

#### Scenario: Datos que no se pueden usar

- **WHEN** una fila no cruza con una póliza importada, es de un anexo o trae `n/N` incoherente
- **THEN** se reporta y esa póliza no se ajusta ni se da por pagada
