## MODIFIED Requirements

### Requirement: Indicadores calculados

El sistema DEBE (MUST) mostrar en `/dashboard` una fila compacta de indicadores calculados en el
backend sobre la cartera del usuario, nunca valores fijos, contra la fecha de hoy en la hora de
Colombia:

- **Pólizas vigentes**: pólizas con `estado = Vigente` cuyo fin es hoy o posterior.
- **Primas emitidas del mes**: suma de la prima anual **inicial** de las pólizas expedidas desde el
  primer día del mes hasta hoy (nuevas y renovaciones; sin las canceladas), con su número de
  pólizas, más la prima con IVA de los anexos expedidos en el mismo periodo (las devoluciones
  restan; sin los de pólizas canceladas).
- **Comisiones del mes**: suma de la comisión inicial de esas mismas pólizas más la de esos mismos
  anexos. Sólo para los perfiles con permiso de ver comisiones.
- **Cartera por cobrar**: saldo de las cuotas con saldo de las pólizas no canceladas, con el saldo
  vencido resaltado. Sólo para los perfiles con permiso de ver cobros.
- **Renovaciones en 30 días**: pólizas renovables con `estado = Vigente` cuyo fin cae entre hoy y
  30 días, con su prima anual, y cuántas renovables vencieron en los últimos 30 días sin renovarse.

Ningún valor DEBE recalcular la liquidación: se leen los valores guardados en cada póliza, anexo y
cuota. La prima inicial de una póliza es su prima guardada menos la de sus anexos.

#### Scenario: Apertura de /dashboard

- **WHEN** el usuario abre `/dashboard`
- **THEN** cada tarjeta muestra el valor calculado sobre las pólizas de su cartera
- **AND** al registrar una póliza vigente expedida hoy, "Pólizas vigentes" aumenta en uno y "Primas emitidas del mes" en su prima anual

#### Scenario: Reglas de cada indicador

- **WHEN** el sistema calcula los indicadores con pólizas vigentes, por vencer, vencidas, canceladas y renovadas, y cuotas al día, vencidas y pagadas
- **THEN** las canceladas y renovadas no cuentan como vigentes, la cancelada no suma primas, la renovable que vence hoy cuenta en "Renovaciones en 30 días", la cuota pagada no suma cartera y la cuota vencida suma también al saldo vencido

#### Scenario: Indicadores según permisos

- **WHEN** un perfil sin permiso de ver comisiones o de ver cobros abre el tablero
- **THEN** no ve la tarjeta de comisiones o la de cartera por cobrar, y el API no le entrega esos valores

#### Scenario: Anexo expedido este mes sobre una póliza de otro mes

- **WHEN** una póliza expedida hace cinco meses recibe hoy un anexo con prima
- **THEN** "Primas emitidas del mes" aumenta en la prima con IVA del anexo y la producción del mes de la póliza no cambia

### Requirement: Producción de los últimos doce meses

El tablero DEBE (MUST) mostrar las primas emitidas por mes de los últimos doce meses, incluido el
actual, y, para quien ve comisiones, las comisiones del mismo mes sobre el mismo eje. Cada póliza
no cancelada cuenta con su prima inicial en el mes de su expedición y cada anexo de una póliza no
cancelada en el mes de **su** expedición. Un mes sin producción DEBE aparecer en cero; las alturas
se calculan frente al mayor valor de la serie. Al señalar un mes, el tablero DEBE mostrar sus
primas, comisiones y número de pólizas; por omisión, el mes en curso.

#### Scenario: Apertura del tablero

- **WHEN** el usuario abre el tablero
- **THEN** el gráfico muestra doce meses con las primas emitidas de cada uno, el mes en curso resaltado y su lectura arriba del gráfico

#### Scenario: Mes con cero producción

- **WHEN** un mes de la serie no tuvo pólizas expedidas
- **THEN** su columna se muestra en cero y las demás conservan su proporción
