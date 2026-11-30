# HU-036 — Comisiones por cobrar a las aseguradoras

## Why

Desde HU-033 cada pago queda aplicado a cuotas con quién lo recibió; HU-034 deja los reversos de
recibos anulados y HU-035 los giros a las aseguradoras, que descuentan la comisión cuando la
aseguradora gira neto. Falta el otro lado del dinero: la comisión que cada aseguradora le debe a
AMER por las primas ya pagadas. Hoy la administradora no sabe cuánta comisión se ha causado, cuánta
le han pagado ni de qué pólizas y cuotas, y no tiene dónde registrar lo que le consigna cada
aseguradora para conciliarlo.

## What Changes

- **Comisión causada**: la comisión neta de la agencia (la de HU-015, después de retenciones) se
  causa cuando la cuota se paga, proporcional a lo pagado, por cualquiera de las dos vías (AMER o
  la aseguradora directo), neta de los reversos de HU-034. Los pagos `sin_dato` (los anteriores a
  HU-033 y lo «Pagado en el sistema anterior» de HU-039) nunca causan comisión por cobrar.
- **Comisión cobrada**: los pagos de comisiones que registra la administradora
  (`PagoComisionAseguradora`, aplicados a cuotas con `AplicacionComision`) más, automáticamente, la
  comisión que AMER ya retuvo en los giros netos registrados (`DetalleGiro.comision`, HU-035). Un
  giro anulado deja de contar.
- **Por cobrar** = causada − cobrada, por cuota y por aseguradora. Una cuota con más cobrado que
  causado (recibo anulado después de cobrar la comisión) queda como «cobrado de más» y se descuenta
  del pago siguiente de esa aseguradora.
- **Registrar un pago de comisiones** recibido de una aseguradora (consecutivo `PC-000001`, fecha,
  medio, referencia, retenciones informadas, observación) seleccionando cuotas con valor parcial o
  «todo lo pendiente» (con un valor recibido menor se aplica de lo más antiguo a lo más nuevo).
  Anularlo (Administrador, con motivo) devuelve lo aplicado a pendiente. Comprobante imprimible.
- **Cobros → Comisiones por cobrar**: resumen por aseguradora (causada, cobrada, por cobrar,
  cuotas, pago más antiguo), detalle por póliza y cuota, registro del pago e historial de pagos.
- Permisos nuevos `comisiones.cobrar` y `comisiones.anular` (sólo Administrador, que es el único
  con `comisiones.ver`). Bitácora de registrar y anular pagos de comisiones.

## Capabilities

### New Capabilities
- `comisiones-por-cobrar`: comisión causada al pagarse las cuotas, comisión cobrada (pagos de la
  aseguradora y giros netos), saldo por cobrar por aseguradora y por cuota, registro y anulación de
  pagos de comisiones, comprobante y la pestaña Comisiones por cobrar.

### Modified Capabilities
- `control-acceso`: acciones nuevas `comisiones.cobrar` y `comisiones.anular`.

## Impact

- API: `PagoComisionAseguradora` y `AplicacionComision` (cobros 0003), `apps/cobros/comisiones.py`,
  la proporción de la comisión en `apps/comisiones/causacion.py` (la usan los giros netos de HU-035
  y esta HU), endpoints `/api/cobros/comisiones-por-cobrar…` y `/api/cobros/pagos-comision…`,
  matriz de permisos, limpieza de la importación.
- SPA: pestaña «Comisiones por cobrar» en `/cobros`, detalle por aseguradora, comprobante
  `/cobros/pagos-comision/:id`.
- Pruebas: pytest, Vitest y `e2e/specs/hu-036-comisiones-por-cobrar.spec.ts`; ajustes de HU-020 y
  de las pruebas de permisos.
- Docs: HU-036 implementada, notas para HU-037 (liquidación «sólo lo pagado»).
