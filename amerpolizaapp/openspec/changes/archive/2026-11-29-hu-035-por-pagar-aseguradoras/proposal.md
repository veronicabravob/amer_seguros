# HU-035 — Por pagar a aseguradoras

## Why

Desde HU-033 cada pago queda con quién lo recibió y aplicado a cuotas, y desde HU-034 los pagos que
recibe AMER llevan recibo y se cuadran en caja. Ese dinero es prima de la aseguradora: AMER debe
girárselo. Hoy nadie sabe cuánto se le debe a cada aseguradora, qué cuotas ya se giraron ni qué
pasa con un recibo anulado después de girar su dinero. El responsable financiero necesita ver el
saldo por aseguradora, registrar los giros (parciales o de todo lo pendiente), descontar la
comisión cuando la aseguradora deja que AMER gire neto y tener un comprobante de cada giro.

## What Changes

- **Lo adeudado** a una aseguradora = las aplicaciones de pagos recibidos por AMER (netas de los
  reversos de HU-034) menos lo ya girado. Los pagos recibidos por la aseguradora directo y los
  `sin_dato` (incluidos los «Pagado en el sistema anterior» de HU-039) nunca generan deuda.
- **Giros**: `GiroAseguradora` (consecutivo `GA-000001`, aseguradora, fecha, medio, referencia,
  totales, estado) y `DetalleGiro` (giro, `AplicacionPago`, valor, comisión). Cada peso girado
  queda atado a la aplicación que lo originó: nada se gira dos veces y cada cuota muestra cuánto se
  ha girado. Se gira seleccionando cuotas (con valor parcial) o «todo lo pendiente».
- **Saldo a favor**: si se anula un recibo cuyo dinero ya se giró, el reverso queda como saldo a
  favor de AMER y se descuenta automáticamente del giro siguiente a esa aseguradora.
- **Giro neto de comisión**: la aseguradora marcada «Gira neto de comisión»
  (`Aseguradora.gira_neto`, en Configuración → Aseguradoras) recibe el giro descontada la comisión
  neta de la agencia de esas cuotas; la comisión descontada queda en el detalle (HU-036 la contará
  como cobrada).
- **Anular un giro** (con motivo, sólo Administrador): lo girado vuelve a quedar pendiente.
- **Cobros → Por pagar a aseguradoras**: resumen por aseguradora (recibido, girado, saldo, cuotas,
  pago más antiguo), detalle por aseguradora con selección de cuotas y registro del giro, historial
  de giros y comprobante imprimible.
- Permisos nuevos `giros.registrar` (Administrador y Cobros) y `giros.anular` (Administrador).
  Bitácora de registrar y anular giros.

## Capabilities

### New Capabilities
- `giros-aseguradoras`: saldo por girar a cada aseguradora, registro y anulación de giros,
  saldo a favor por recibos anulados, giro neto de comisión, comprobante y la página Por pagar a
  aseguradoras.

### Modified Capabilities
- `control-acceso`: acciones nuevas `giros.registrar` y `giros.anular`.
- `aseguradoras`: la aseguradora gana la opción «Gira neto de comisión».

## Impact

- API: `GiroAseguradora` y `DetalleGiro` (cobros 0002), `Aseguradora.gira_neto` (catalogos 0009),
  `apps/cobros/giros.py`, endpoints `/api/cobros/por-pagar…` y `/api/cobros/giros…`, matriz de
  permisos y esquemas de aseguradora.
- SPA: pestaña «Por pagar a aseguradoras» en `/cobros`, detalle por aseguradora, comprobante
  `/cobros/giros/:id`, interruptor en el formulario de aseguradora.
- Pruebas: pytest, Vitest y `e2e/specs/hu-035-por-pagar-aseguradoras.spec.ts`; ajustes de HU-020 y
  de las pruebas de permisos.
