# HU-034 — Recibos de caja y cuadre de caja

|  |  |
|---|---|
| **Estado** | **Pendiente** (esbozo derivado del diseño de HU-033) |
| **Épica** | E10 — Cobros |
| **Prioridad** | Must |
| **Depende de** | HU-033 (cuotas, `PagoCobro.recibido_por`, `AplicacionPago`) |

## Historia

**Como** persona de Cobros que recibe dinero en la oficina
**quiero** emitir un recibo por cada pago que recibe AMER y cuadrar la caja al final del día
**para** que el efectivo y las transferencias recibidas cuadren con los recibos y se sepa qué se
debe girar a cada aseguradora.

## Alcance (modelo de datos: design D12 de HU-033)

- `ReciboCaja` (en `apps.cobros`): consecutivo por sede (único), fecha, sede, cliente, valor,
  medio, estado (Emitido, Anulado + motivo), `cuadre` (nulo hasta cerrar la caja).
- `PagoCobro.recibo` (FK nula, se agrega): un recibo agrupa uno o más pagos del mismo cliente con
  `recibido_por = amer`. Los pagos recibidos por la aseguradora directo **nunca** llevan recibo.
- `CuadreCaja`: sede, usuario, fecha, totales por medio calculados de sus recibos, efectivo contado,
  diferencia y estado (Abierto, Cerrado).
- Pestaña «Recibos y caja» en `/cobros` (hoy marcador sin acción en Por cobrar).

## Criterios de aceptación

### CA-1 — Recibo al registrar un pago recibido por AMER
**CUANDO** Cobros registra en la cartera un pago con «¿Quién recibió?» = AMER
**ENTONCES** se genera el recibo con el siguiente consecutivo de la sede, imprimible, con cliente, pólizas, cuotas abonadas, valor y medio.

### CA-2 — Sin recibo para pagos directos a la aseguradora
**CUANDO** el pago lo recibió la aseguradora directamente
**ENTONCES** no se genera recibo ni entra al cuadre de caja.

### CA-3 — Cuadre de caja
**CUANDO** al final del día se cierra la caja de la sede indicando el efectivo contado
**ENTONCES** se ven los totales por medio de los recibos del día, la diferencia contra lo contado, y los recibos quedan asociados al cuadre cerrado.

### CA-4 — Anular un recibo
**CUANDO** se anula un recibo con un motivo
**ENTONCES** el recibo queda Anulado, sus pagos se revierten en las cuotas (registro de reverso: los pagos son inmutables) y, si la caja ya estaba cerrada, la anulación se refleja en el cuadre siguiente.

## Reglas y decisiones pendientes

- Cómo se revierte un pago inmutable al anular (pago de reverso con valor negativo aplicado a las
  mismas cuotas, o `PagoCobro.anulado_por`): decidir en el diseño de HU-034.
- Formato del consecutivo por sede y si el recibo se imprime en PDF.
- Permisos: probablemente `cobros.registrar` para emitir y una acción nueva `caja.cuadrar`.
