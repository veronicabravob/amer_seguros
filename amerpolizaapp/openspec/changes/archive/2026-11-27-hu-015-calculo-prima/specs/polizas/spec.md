## MODIFIED Requirements

### Requirement: Valores liquidados

La tarjeta lateral DEBE (MUST) mostrar prima anual, prima neta, gastos, IVA, comisión, valor
asegurado y total a pagar tal como se guardaron con la póliza, coherentes entre sí: prima neta más
el IVA de la prima es la prima anual, y el total a pagar es prima neta más gastos más IVA. La
comisión DEBE mostrarse sólo a quien tiene `comisiones.ver`; para los demás el API NO DEBE
entregarla y la fila NO DEBE aparecer. A quien tiene `comisiones.ver` la tarjeta DEBE mostrarle
además las retenciones de la aseguradora y la comisión neta guardadas (HU-015); para los demás el
API NO DEBE entregar retenciones ni comisión neta.

#### Scenario: Tarjeta lateral coherente

- **WHEN** la administradora consulta la tarjeta lateral de una póliza
- **THEN** ve prima anual, prima neta, gastos, IVA, comisión, retenciones, comisión neta, valor asegurado y total a pagar en pesos
- **AND** la prima neta más el IVA de la prima suma la prima anual y el total a pagar suma prima neta, gastos e IVA

#### Scenario: Sin permiso de comisiones

- **WHEN** un usuario de Cobros consulta el detalle de una póliza
- **THEN** la tarjeta lateral no muestra las filas de comisión, retenciones ni comisión neta
- **AND** el API entrega `pct_comision`, `valor_comision`, las retenciones y `comision_neta` en `null`
