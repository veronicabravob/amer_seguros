# cancelacion-polizas Specification

## Purpose
Permite cancelar desde la aplicación una póliza en vigor, dejando constancia de la fecha, el motivo
del catálogo, la observación y quién la canceló, y define cómo se muestra y qué deja de ocurrir.

## Requirements

### Requirement: Cancelar una póliza en vigor

Quien tiene `polizas.cancelar` DEBE (MUST) poder cancelar una póliza con estado Vigente que no ha
vencido (Vigente o Por vencer) con «Cancelar póliza» en su detalle. El diálogo DEBE pedir la fecha
de cancelación (por omisión hoy), un motivo activo marcado «Cancelación» y una observación
obligatoria de hasta 1000 caracteres. La fecha NO DEBE ser futura ni anterior al inicio de la
vigencia (si la póliza aún no empieza, sólo se admite hoy). Al guardar, la póliza DEBE quedar
Cancelada con la fecha, el motivo, la observación, el usuario y el momento del registro, y el
historial DEBE registrar el cambio de estado con el motivo y la observación. Una póliza Cancelada,
Renovada o vencida NO DEBE poder cancelarse (`409`), y la cancelación NO DEBE poder revertirse.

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
