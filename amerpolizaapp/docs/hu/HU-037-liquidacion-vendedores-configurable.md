# HU-037 — Liquidación de vendedores configurable (por emisión o sólo lo pagado)

|  |  |
|---|---|
| **Estado** | **Pendiente** (esbozo derivado del diseño de HU-033) |
| **Épica** | E10 — Cobros |
| **Prioridad** | Should |
| **Depende de** | HU-017, HU-018 (comisión del vendedor congelada), HU-033 (pagos aplicados a cuotas) |

## Historia

**Como** administradora de la agencia
**quiero** elegir si a los vendedores se les liquida la comisión cuando se emite la póliza o sólo
sobre lo que el cliente ya pagó
**para** no pagar comisiones de pólizas que el cliente nunca pagó.

## Alcance (modelo de datos: design D12 de HU-033)

- Parámetro de agencia `liquidacion_vendedores`: `emision` (por omisión, el comportamiento actual
  de HU-018: la comisión congelada del vendedor se liquida por fecha de expedición) o `pagado`.
- En `pagado`: comisión del vendedor en el periodo = Σ sobre las cuotas con pagos aplicados en el
  periodo de `vendedor_total_pagar × aplicado en el periodo / total_pagar`.
- `LiquidacionVendedor` (vendedor, desde, hasta, modo, total, estado) y `DetalleLiquidacion`
  (póliza, cuota nula, base, valor) para congelar lo liquidado y no pagarlo dos veces.

## Criterios de aceptación

### CA-1 — Por emisión (por omisión)
**CUANDO** la agencia liquida por emisión
**ENTONCES** la consulta del periodo (HU-018) sigue igual: pólizas expedidas en el periodo con su comisión congelada.

### CA-2 — Sólo lo pagado
**CUANDO** la agencia cambia a «sólo lo pagado» y un cliente pagó 3 de 12 cuotas en el periodo
**ENTONCES** el vendedor recibe en ese periodo la parte proporcional de su comisión a lo pagado, y el resto se liquidará cuando se paguen las demás cuotas.

### CA-3 — Sin doble pago
**CUANDO** se cierra una liquidación del periodo
**ENTONCES** queda congelada con su detalle y lo liquidado no vuelve a entrar en otro periodo, aunque cambie el modo.

### CA-4 — Cambio de modo
**CUANDO** la administradora cambia el modo de liquidación
**ENTONCES** el cambio rige desde el periodo siguiente y queda en la bitácora.

## Nota de HU-035 (implementada)

- Girar a la aseguradora no cambia lo pagado por el cliente: la base de «sólo lo pagado» sigue
  siendo `AplicacionPago` (netas de reversos), no los giros. Un recibo anulado después de girar
  deja su reverso en el periodo de la anulación, igual que en HU-034.

## Nota de HU-036 (implementada)

- La comisión de la **agencia** ya se causa por cuota con lo pagado: `apps/cobros/comisiones.py`
  (`cuotas_comision`) da, por cuota, el pagado que causa (pagos `amer` y `aseguradora`, netos de
  reversos, **sin** `sin_dato`), la causada (bruta, retenciones, neta), la cobrada (pagos de
  comisiones y giros netos) y el saldo. La proporción y el redondeo viven en
  `apps/comisiones/causacion.py` (`proporcional`, `causada_por_cuota`, telescópica: la póliza
  pagada causa exactamente su comisión, sin diferencias de un peso). «Sólo lo pagado» debe usar la
  misma función sobre `vendedor_total_pagar` (o `vendedor_valor_comision`) para no duplicar la
  fórmula ni los redondeos.
- Excluir los pagos `sin_dato` como HU-035 y HU-036: lo «Pagado en el sistema anterior» no causa
  comisión en la aplicación (pendiente de confirmar con AMER si el vendedor ya se liquidó por eso).
- Decidir con AMER si «sólo lo pagado» liquida al vendedor cuando el cliente paga (causada, como
  aquí) o sólo cuando la aseguradora le paga la comisión a AMER (**cobrada**: `AplicacionComision`
  de pagos registrados + `DetalleGiro.comision` de giros registrados). Si es lo cobrado, una
  anulación de pago de comisiones o de giro neto después de liquidar deja al vendedor liquidado de
  más: se descuenta en el periodo siguiente, como los reversos de HU-034.
- El periodo de un reverso o de una anulación es su fecha (no la del pago original).
