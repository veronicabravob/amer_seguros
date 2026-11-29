# HU-036 — Comisiones por cobrar a las aseguradoras

|  |  |
|---|---|
| **Estado** | **Implementada** (2026-11-29, cambio `openspec/changes/archive/2026-11-29-hu-036-comisiones-por-cobrar`) |
| **Épica** | E10 — Cobros |
| **Prioridad** | Should |
| **Depende de** | HU-015 (comisión neta congelada), HU-020, HU-033 (cuotas pagadas), HU-034 (reversos), HU-035 (giros netos) |
| **Habilita** | HU-037 (la comisión causada y cobrada por cuota) |

## Historia

**Como** administradora de la agencia
**quiero** saber qué comisiones me deben las aseguradoras por las primas ya pagadas y registrar
lo que me pagan
**para** cobrar a tiempo las comisiones y conciliar los pagos de cada aseguradora.

## Alcance (modelo de datos: design D12 de HU-033; decisiones en el design de HU-036)

- **Causada**: la comisión neta de la agencia (HU-015, después de retenciones) se causa cuando la
  cuota se paga, proporcional a lo pagado, por cualquiera de las dos vías (AMER o aseguradora
  directo), neta de los reversos de HU-034. Se **deriva** (no hay tabla `ComisionCausada`).
- **Cobrada**: `PagoComisionAseguradora` (consecutivo `PC-000001`, aseguradora, fecha, medio,
  referencia, retenciones informadas, observación, valor, estado Registrado/Anulado + motivo)
  aplicado a cuotas con `AplicacionComision` (pago, cuota, valor) **más** la comisión retenida en
  los giros netos registrados (`DetalleGiro.comision`, HU-035), que cuenta sola.
- **Por cobrar** = causada − cobrada, por cuota y por aseguradora.
- Pestaña «Comisiones por cobrar» en `/cobros` (`/cobros/comisiones`), detalle por aseguradora
  (`/cobros/comisiones/:id`) y comprobante imprimible (`/cobros/pagos-comision/:id`).

## Criterios de aceptación

### CA-1 — Comisión causada al pagarse la cuota
**CUANDO** se paga una cuota de una póliza con comisión neta
**ENTONCES** la comisión proporcional a lo pagado queda causada y por cobrar a la aseguradora.

### CA-2 — Listado por aseguradora
**CUANDO** la administradora abre «Comisiones por cobrar»
**ENTONCES** ve por aseguradora la comisión causada, la cobrada y el saldo, con el detalle por póliza y cuota.

### CA-3 — Registrar el pago de comisiones
**CUANDO** registra un pago de comisiones de una aseguradora aplicándolo a pólizas o cuotas
**ENTONCES** el saldo por cobrar disminuye y el pago queda con su referencia y retenciones.

### CA-4 — Sin permiso de comisiones
**CUANDO** un perfil sin `comisiones.ver` entra a Cobros
**ENTONCES** no ve la pestaña ni el API le entrega valores de comisión (403).

## Reglas (decididas en el design de HU-036)

- RN-1 — **Causación** (D2): pagado que causa de una cuota = Σ `AplicacionPago.valor` de pagos
  `amer` y `aseguradora` (los reversos entran en negativo). Por póliza, en orden de cuota, con
  `P_k` el pagado acumulado (tope `total_pagar`): `causada_k = r(neta × P_k / total) −
  r(neta × P_{k−1} / total)`, `r` = redondeo al peso de HU-015. La póliza pagada causa
  exactamente su comisión neta (sin diferencias de un peso). Igual para la bruta; retenciones =
  bruta − neta. Una sola función (`apps/comisiones/causacion.py`), la misma del giro neto.
- RN-2 — **Sin dato** (D2): los pagos `sin_dato` (lo «Pagado en el sistema anterior» de HU-039 y
  los pagos de HU-029 anteriores a las cuotas) **nunca** causan comisión por cobrar: se supone
  cobrada o gestionada fuera de la aplicación. Lo que se pague en la aplicación sobre una póliza
  importada sí causa, con la comisión importada.
- RN-3 — **Cobrada** (D3): pagos de comisiones registrados + `DetalleGiro.comision` de giros
  registrados; anular un pago o un giro la devuelve a por cobrar. Pólizas canceladas incluidas.
- RN-4 — **Registrar** (D4): cuotas seleccionadas (valor parcial > 0 y ≤ saldo) o «todo lo
  pendiente»; con un **valor recibido** menor se aplica de la cuota pagada hace más tiempo a la más
  reciente. Fecha ≤ hoy, medio y referencia obligatoria; retenciones informadas (≥ 0, sólo
  informativas: la causada ya es neta). El pago debe valer más que cero.
- RN-5 — **Cobrado de más** (D5): un recibo anulado después de cobrar la comisión (por un pago o
  por un giro neto) deja la cuota en saldo negativo, que el pago siguiente descuenta **siempre**;
  si el giro siguiente es neto, su detalle negativo lleva comisión negativa y la salda solo.
- RN-6 — **Anular** (D6): sólo `comisiones.anular`, motivo de 10 a 300 caracteres. No se edita.
- RN-7 — **Permisos** (D7): `comisiones.cobrar` (ver y registrar) y `comisiones.anular`, ambas
  sólo del Administrador (el único con `comisiones.ver`, HU-020 RN-2). Una prueba de la matriz
  exige `comisiones.ver` a quien tenga alguna.
- RN-8 — **Bitácora** (D8): «Registró el pago de comisiones PC-000001 de <aseguradora> por $ X
  (N cuotas)» y «Anuló el pago de comisiones PC-000001: motivo».

## Datos y API (Django Ninja)

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/cobros/comisiones-por-cobrar` | Por aseguradora: causada, cobrada (y en giros netos), por cobrar, cobrado de más, cuotas y pago más antiguo |
| GET | `/api/cobros/comisiones-por-cobrar/{aseguradora_id}` | Cuotas con pagado, vías, bruta, retenciones, causada, cobrada (pagos y giros) y por cobrar; `saldadas=true` incluye las cobradas |
| POST | `/api/cobros/pagos-comision` | `{aseguradora_id, fecha, medio, referencia, observacion, retenciones, todo, valor?, cuotas: [{cuota_id, valor?}]}` → 201 comprobante; 409 `pago_comision_sin_saldo` |
| GET | `/api/cobros/pagos-comision` | `aseguradora`, `pagina`, `tam` (25 por página) |
| GET | `/api/cobros/pagos-comision/{id}` | Comprobante: aseguradora, cuotas cobradas, retenciones, cobrado de más descontado, valor, anulación |
| POST | `/api/cobros/pagos-comision/{id}/anular` | `{motivo}`. `comisiones.anular`; 409 si ya está anulado |

Migración: `cobros 0003_pagos_comision_aseguradoras` (reversible; lo causado hasta hoy queda por
cobrar, salvo lo retenido en giros netos). La limpieza de la importación (`--limpiar`) borra
antes los pagos de comisiones, los giros, los recibos y los cuadres.

## Pendiente de decisión con AMER

- Pólizas importadas: ¿la comisión de lo «Pagado en el sistema anterior» ya se cobró (supuesto
  actual: no se lleva por cobrar) o hay comisiones de ese histórico que aún deben las
  aseguradoras?
- ¿La aseguradora paga la comisión **neta** de retenciones (supuesto actual) y con qué soporte
  (certificado de retención, factura de la agencia)? ¿Hace falta facturar la comisión?
- Recibo anulado después de cobrar la comisión: ¿se descuenta del pago siguiente (actual) o se le
  devuelve a la aseguradora?
- ¿Alguien más que el Administrador (p. ej. Cobros) debe poder registrar o consultar los pagos de
  comisiones? Hoy HU-020 lo impide.
- Anexos que cambian la prima o la comisión: hoy la causada se recalcula con la póliza vigente.
  ¿Debe congelarse lo causado al momento del pago?
- Formato del consecutivo (`PC-000001`).

## Hecho cuando

- [x] Unitarias: proporción y causada telescópica (bordes: cero, negativo, sin total, tope,
  redondeo), causada por ambas vías, exclusión de `sin_dato` (también en pólizas importadas),
  reversos, giro neto contado como cobrado y su anulación, recibo anulado después del giro neto,
  pago parcial, todo, todo con valor, cobrado de más, validaciones, otra aseguradora, permisos,
  anulación, listado y comprobante, restricciones, limpieza, endpoints, matriz y migración.
- [x] Vitest: pestañas, resumen e historial, selección con valor parcial, todo con valor recibido y
  cobrado de más, cuotas cobradas, comprobante y anulación.
- [x] E2E `e2e/specs/hu-036-comisiones-por-cobrar.spec.ts`: un `test()` por escenario de la spec.
