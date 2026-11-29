# HU-034 — Recibos de caja y cuadre de caja

## Why

HU-033 deja cada pago con quién lo recibió (AMER o la aseguradora directo) y aplicado a cuotas,
pero cuando el cliente le paga a AMER en la oficina no queda un comprobante para el cliente ni un
control del dinero que entró a la caja de la sede. Cobros necesita entregar un recibo numerado por
cada pago que recibe, cuadrar al final del día lo recibido por medio de pago contra el efectivo
contado y poder anular un recibo mal emitido sin borrar la historia. Es además la base de HU-035
(lo que AMER debe girar a cada aseguradora sale de los pagos recibidos por AMER).

## What Changes

- **Recibo de caja**: al registrar en la cartera un pago recibido por AMER se emite un recibo con
  el siguiente consecutivo de la sede (`RC01-000001`), con cliente, pólizas, cuotas abonadas,
  valor, medio y referencia. Los pagos recibidos por la aseguradora directo (o «Sin dato») nunca
  llevan recibo. El modal de pago ofrece «Ver e imprimir recibo».
- **Recibo imprimible**: página de detalle del recibo con versión de impresión (el navegador lo
  imprime o lo guarda en PDF).
- **Anulación de recibos** con motivo: el recibo queda Anulado y cada uno de sus pagos se revierte
  con un **pago de reverso** (valor negativo aplicado a las mismas cuotas): las cuotas recuperan su
  saldo, los pagos originales no se tocan y toda suma sobre los pagos o sus aplicaciones queda
  neta. Exige la acción nueva `caja.anular` (Administrador).
- **Cuadre de caja** por sede y día: la caja en curso muestra los recibos aún no cuadrados, los
  totales por medio de pago y las anulaciones de recibos de cajas ya cerradas; al cerrarla se
  indica el efectivo contado, se calcula la diferencia contra el efectivo esperado y los recibos
  quedan asociados al cuadre. Una anulación posterior al cierre se descuenta en el cuadre
  siguiente. Exige la acción nueva `caja.cuadrar` (Administrador y Cobros).
- **Cobros → Recibos y caja**: la pestaña que HU-033 dejó como marcador pasa a ser una página con
  la caja en curso, el listado de recibos (búsqueda, estado, sede, fechas) y los cuadres cerrados.
- Bitácora: emitir, anular y cerrar caja quedan auditados; la anulación queda también en la
  actividad de la póliza y en su bitácora de cobro.

## Capabilities

### New Capabilities
- `recibos-caja`: recibo de caja por pago recibido por AMER, consecutivo por sede, impresión,
  anulación con reverso, cuadre de caja por sede y día, y la página Recibos y caja.

### Modified Capabilities
- `bitacora-cobro`: el registro de un pago recibido por AMER emite su recibo; la bitácora muestra
  el recibo y los reversos.
- `control-acceso`: acciones nuevas `caja.cuadrar` (Administrador y Cobros) y `caja.anular`
  (Administrador).

## Impact

- API: modelos `ReciboCaja` y `CuadreCaja` (`apps.cobros`, migración 0001),
  `PagoCobro.recibo` y `PagoCobro.reversa_de` (polizas 0013, reversible), `apps/cobros/recibos.py`
  y `apps/cobros/caja.py`, endpoints `/api/cobros/recibos…`, `/api/cobros/caja…` y
  `/api/cobros/cuadres…`, matriz de permisos.
- SPA: pestañas de `/cobros`, página Recibos y caja, detalle imprimible del recibo y del cuadre,
  modal de pago con enlace al recibo, bitácora con recibo y reverso.
- Pruebas: pytest, Vitest y `e2e/specs/hu-034-recibos-cuadre-caja.spec.ts`; ajustes en HU-020,
  HU-029 y HU-033 (acciones nuevas y confirmación del recibo en el modal de pago).
