# HU-035 — Por pagar a aseguradoras

|  |  |
|---|---|
| **Estado** | **Pendiente** (esbozo derivado del diseño de HU-033) |
| **Épica** | E10 — Cobros |
| **Prioridad** | Must |
| **Depende de** | HU-033 (`AplicacionPago`, `recibido_por`), HU-034 (recibos y caja) |

## Historia

**Como** responsable financiero de la agencia
**quiero** ver cuánto le debo a cada aseguradora por las primas que cobró AMER y registrar los
giros que les hago
**para** pagarles a tiempo y no confundir lo que pagó el cliente directo a la aseguradora.

## Alcance (modelo de datos: design D12 de HU-033)

- Lo adeudado a una aseguradora = Σ `AplicacionPago.valor` de pagos con `recibido_por = amer` −
  lo ya girado. Los pagos con `recibido_por = aseguradora` (directo) y `sin_dato` **no** generan
  deuda.
- `GiroAseguradora` (aseguradora, fecha, valor, referencia, medio, estado) y `DetalleGiro` (giro,
  `aplicacion` FK a `AplicacionPago`, valor): giros parciales y trazabilidad por cuota.
- Opción por aseguradora de girar neto de comisión (`Aseguradora.gira_neto`, se agrega) cuando
  AMER descuenta su comisión al girar (enlaza con HU-036).
- Pestaña «Por pagar a aseguradoras» en `/cobros`.

## Criterios de aceptación

### CA-1 — Saldo por aseguradora
**CUANDO** AMER recibió pagos de cuotas de pólizas de una aseguradora
**ENTONCES** «Por pagar a aseguradoras» muestra por aseguradora el total recibido, lo girado y el saldo por girar, con el detalle por póliza y cuota.

### CA-2 — Pagos directos no generan deuda
**CUANDO** el cliente pagó directamente a la aseguradora
**ENTONCES** ese pago no aparece en lo adeudado a la aseguradora.

### CA-3 — Registrar un giro
**CUANDO** se registra un giro a una aseguradora seleccionando las cuotas (o un valor parcial)
**ENTONCES** el saldo por girar disminuye, el giro queda con su referencia y cada cuota muestra cuánto se ha girado.

### CA-4 — Giro neto de comisión
**CUANDO** la aseguradora está marcada para girar neto
**ENTONCES** el valor sugerido del giro descuenta la comisión de la agencia de esas cuotas y la comisión queda como cobrada (HU-036).

## Decisiones pendientes

- Si los giros se aprueban antes de salir (flujo de aprobación) y si se exporta un soporte.
- Permiso nuevo `aseguradoras.girar` en la matriz de HU-020.
- HU-034 (design D5): un recibo anulado deja pagos de reverso (`recibido_por = amer`, valor y
  aplicaciones negativas a las mismas cuotas), así que Σ `AplicacionPago.valor` ya es neto. Falta
  decidir qué pasa si la cuota ya se giró: lo girado supera lo adeudado y queda saldo a favor con la
  aseguradora (descontarlo del giro siguiente o pedir la devolución).
