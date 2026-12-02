# cancelacion-polizas Specification

## Purpose
Permite cancelar desde la aplicación una póliza en vigor, dejando constancia de la fecha, el motivo
del catálogo, la observación, quién la canceló y la devolución de prima a prorrata; define cómo se
muestra, qué deja de ocurrir y cómo se reactiva.

## Requirements

### Requirement: Cancelar una póliza en vigor

Quien tiene `polizas.cancelar` DEBE (MUST) poder cancelar una póliza con estado Vigente que no ha
vencido (Vigente o Por vencer) con «Cancelar póliza» en su detalle. El diálogo DEBE pedir la fecha
de cancelación (por omisión hoy), un motivo activo marcado «Cancelación» y una observación
obligatoria de hasta 1000 caracteres. La fecha NO DEBE ser futura ni anterior al inicio de la
vigencia (si la póliza aún no empieza, sólo se admite hoy). Al guardar, la cancelación DEBE quedar
registrada con la fecha, el motivo, la observación, la devolución, el usuario y el momento, la
póliza DEBE quedar Cancelada y el historial DEBE registrar el cambio de estado con el motivo, la
observación y la devolución. Una póliza Cancelada, Renovada o vencida NO DEBE poder cancelarse
(`409`). Una cancelación PUEDE revertirse reactivando la póliza.

#### Scenario: Cancelación con motivo y observación

- **WHEN** el Administrador cancela una póliza vigente con la fecha de hoy, el motivo «Vendió el objeto» y una observación
- **THEN** la póliza queda Cancelada, el detalle muestra la fecha, el motivo, la observación y quién la canceló
- **AND** el historial registra el cambio de estado con el motivo

#### Scenario: Datos incompletos o fuera de rango

- **WHEN** se intenta cancelar sin observación, con un motivo que no es de cancelación o con una fecha futura o anterior al inicio
- **THEN** el sistema responde `422` en el campo y la póliza sigue Vigente

#### Scenario: Póliza que no está en vigor

- **WHEN** se intenta cancelar una póliza ya cancelada, renovada o vencida
- **THEN** el detalle no ofrece «Cancelar póliza» y el API responde `409`

#### Scenario: Sin motivos de cancelación en el catálogo

- **WHEN** no hay motivos activos marcados «Cancelación» y el Administrador abre «Cancelar póliza»
- **THEN** el diálogo indica que no hay motivos de cancelación y enlaza a Configuración › Motivos

#### Scenario: Sin permiso para cancelar

- **WHEN** un asesor comercial abre el detalle de su póliza vigente
- **THEN** no ve «Cancelar póliza» y el API le responde `403` si intenta cancelarla

### Requirement: Efectos de la cancelación

Una póliza cancelada NO DEBE (MUST NOT) cobrarse: sus cuotas con saldo dejan de figurar en la
cartera por cobrar y en los avisos de cobro, y los pagos ya registrados DEBEN conservarse. NO DEBE
poder renovarse ni recibir anexos, cada acción deshabilitada con su motivo. Un motivo usado en una
cancelación NO DEBE poder eliminarse del catálogo; sólo inactivarse.

#### Scenario: Cuotas y pagos tras cancelar

- **WHEN** se cancela una póliza con una cuota pagada y otras pendientes
- **THEN** el pago se conserva en su cartera y las cuotas pendientes dejan de aparecer en Por cobrar
- **AND** la póliza ya no se puede renovar ni recibir anexos

### Requirement: Devolución de prima a prorrata

Al cancelar, el diálogo DEBE (MUST) mostrar la devolución sugerida para la fecha elegida, calculada
por el backend por días: días de vigencia, días causados (del inicio a la fecha), días no causados,
prima neta no causada, IVA correspondiente y total a devolver = prima con IVA × días no causados /
días de vigencia, redondeado al centavo. Si la póliza tiene anexos con prima, la prima inicial se
prorratea sobre la vigencia de la póliza y la de cada anexo sobre su propio periodo (de su inicio
al fin de la vigencia), y la devolución es la suma (nunca negativa). Los gastos de expedición NO
DEBEN devolverse. El valor a registrar DEBE poder editarse (entre $ 0 y el total de la póliza;
vacío = el sugerido) y DEBE guardarse con la cancelación junto al sugerido, mostrarse en el detalle
y en el historial. El ajuste de comisión de la agencia (comisión × no causados / vigencia, con la
misma regla para los anexos) DEBE calcularse y guardarse siempre, pero sólo mostrarse y poder
editarse con `comisiones.ver` (entre $ 0 y la comisión); no afecta todavía las comisiones por
cobrar.

#### Scenario: Devolución sugerida y registrada

- **WHEN** se cancela hoy una póliza de 330 días de vigencia que empezó hace 30 días y se registra otra devolución
- **THEN** el diálogo muestra 330 días, 30 causados, 300 no causados, la prima neta y el IVA no causados y el total sugerido
- **AND** el detalle y el historial muestran la devolución registrada, y el ajuste de comisión sólo a quien tiene `comisiones.ver`

#### Scenario: Ejemplo de AMER

- **WHEN** una póliza de 365 días se cancela a los 200 días
- **THEN** la devolución sugerida es la prima con IVA de los 165 días no causados

#### Scenario: Póliza con un anexo

- **WHEN** una póliza con un anexo que empezó a mitad de la vigencia se cancela
- **THEN** la devolución sugerida suma la prima inicial no causada sobre la vigencia y la del anexo no causada sobre su propio periodo

### Requirement: Reactivar una póliza cancelada

Quien tiene `polizas.cancelar` DEBE (MUST) poder reactivar una póliza Cancelada con «Reactivar
póliza»: fecha (por omisión hoy; ni futura ni anterior a la cancelación) y observación
obligatoria. La póliza DEBE volver a Vigente (si su vigencia ya terminó, el estado por fechas la
muestra Vencida), sus cuotas pendientes DEBEN volver a cobrarse y la cancelación DEBE conservarse
en el historial como no vigente, con su devolución anulada. El historial DEBE registrar la
reactivación como cambio de estado. Una póliza que no está cancelada NO DEBE reactivarse (`409`),
y una reactivada PUEDE volver a cancelarse.

#### Scenario: Reactivación tras el pago

- **WHEN** el Administrador reactiva una póliza cancelada por no pago con la observación «El cliente pagó»
- **THEN** la póliza vuelve a Vigente, sus cuotas pendientes vuelven a Por cobrar y el historial muestra la cancelación y la reactivación

#### Scenario: Reactivación sin observación o con fecha inválida

- **WHEN** se intenta reactivar sin observación, con fecha futura o anterior a la cancelación
- **THEN** el sistema responde `422` en el campo y la póliza sigue Cancelada
