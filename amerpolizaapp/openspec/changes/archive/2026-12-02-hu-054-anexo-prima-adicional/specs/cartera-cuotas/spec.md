## MODIFIED Requirements

### Requirement: Regeneración sin tocar lo pagado

Cuando cambia el total a pagar (anexo) o la periodicidad de una póliza, el sistema DEBE (MUST)
regenerar sólo las cuotas sin abonos y repartir lo pendiente en las fechas del nuevo plan. Las
cuotas pagadas o con abonos NO DEBEN borrarse ni perder lo pagado. Si todas las fechas del plan ya
tienen cuotas con abonos, lo pendiente queda en una cuota nueva que vence 30 días después del
inicio del último anexo con prima (o en la última fecha del plan si no hay anexos). Cambiar la
periodicidad exige poder editar la póliza y que no esté cancelada.

#### Scenario: Anexo que sube el total con una cuota pagada

- **WHEN** una póliza Mensual tiene su primera cuota pagada y un anexo sube el total a pagar
- **THEN** la primera cuota conserva su valor y su pago
- **AND** la diferencia se reparte en las cuotas pendientes y la suma de todas las cuotas es el nuevo total

#### Scenario: Anexo sobre una póliza ya pagada

- **WHEN** una póliza de contado ya pagada recibe un anexo de cobro adicional
- **THEN** la cartera muestra una cuota nueva por el total del anexo que vence 30 días después de su inicio, y la cuota pagada conserva su pago
