# HU-035 — Por pagar a aseguradoras

|  |  |
|---|---|
| **Estado** | **Implementada** (2026-11-29, cambio `openspec/changes/archive/2026-11-29-hu-035-por-pagar-aseguradoras`) |
| **Épica** | E10 — Cobros |
| **Prioridad** | Must |
| **Depende de** | HU-033 (`AplicacionPago`, `recibido_por`), HU-034 (recibos y reversos), HU-020 |
| **Habilita** | HU-036 (la comisión descontada en un giro neto cuenta como cobrada) |

## Historia

**Como** responsable financiero de la agencia
**quiero** ver cuánto le debo a cada aseguradora por las primas que cobró AMER y registrar los
giros que les hago
**para** pagarles a tiempo y no confundir lo que pagó el cliente directo a la aseguradora.

## Alcance (modelo de datos: design D12 de HU-033; decisiones en el design de HU-035)

- Lo adeudado a una aseguradora = Σ `AplicacionPago.valor` de pagos con `recibido_por = amer`
  (netos de los reversos de HU-034) − lo ya girado. Los pagos con `recibido_por = aseguradora`
  (directo) y `sin_dato` (incluido lo «Pagado en el sistema anterior» de HU-039) **no** generan
  deuda.
- `GiroAseguradora` (consecutivo `GA-000001`, aseguradora, fecha, medio, referencia, observación,
  primas, comisión, valor, estado Registrado/Anulado + motivo) y `DetalleGiro` (giro, `aplicacion`
  FK a `AplicacionPago`, valor, comisión): giros parciales y trazabilidad por cuota; nada se gira
  dos veces.
- `Aseguradora.gira_neto` («Gira neto de comisión», en Configuración → Aseguradoras).
- Pestaña «Por pagar a aseguradoras» en `/cobros` (`/cobros/por-pagar`), detalle por aseguradora
  (`/cobros/por-pagar/:id`) y comprobante imprimible (`/cobros/giros/:id`).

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

## Reglas (decididas en el design de HU-035)

- RN-1 — **Unidad** (D2): lo pendiente se lleva por aplicación de pago `amer`
  (`valor − Σ DetalleGiro.valor` de giros registrados) y se muestra agrupado por cuota. Se incluyen
  las pólizas canceladas (el dinero se recibió).
- RN-2 — **Giro** (D3): por cuotas seleccionadas (valor parcial > 0 y ≤ pendiente) o «Girar todo
  lo pendiente»; fecha ≤ hoy, medio y referencia obligatoria. Dentro de la cuota se reparte primero
  a las aplicaciones negativas y luego a las positivas de la más antigua. El giro debe valer más
  que cero.
- RN-3 — **Giro neto** (D4): comisión de cada detalle = `comision_neta × girado / total_pagar`,
  redondeada al peso; valor del giro = primas − comisión. La comisión queda en
  `DetalleGiro.comision`.
- RN-4 — **Recibo anulado después de girar** (D5): el reverso deja la cuota con pendiente negativo
  = **saldo a favor de AMER**, que se descuenta **siempre** del giro siguiente a esa aseguradora.
  Si el saldo total es ≤ 0 no se puede girar. Un pago anulado antes de girarse no se lista
  (original y reverso suman cero) y el giro siguiente los salda juntos.
- RN-5 — **Anular un giro** (D6): sólo Administrador, motivo de 10 a 300 caracteres; lo girado
  vuelve a quedar pendiente. Un giro no se edita.
- RN-6 — **Permisos** (D7): `giros.registrar` (Administrador y Cobros) ve Por pagar, el historial
  y los comprobantes y registra giros; `giros.anular` (Administrador) anula. Los valores de
  comisión sólo los recibe quien tiene `comisiones.ver` (HU-020 RN-2); Cobros ve el neto a girar.
- RN-7 — **Bitácora** (D8): «Registró el giro GA-000001 a <aseguradora> por $ X (N cuotas)» y
  «Anuló el giro GA-000001: motivo». El cambio de «Gira neto» queda en la edición de la aseguradora.

## Datos y API (Django Ninja)

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/cobros/por-pagar` | Por aseguradora: recibido, girado, saldo, a favor, comisión, neto, cuotas y pago más antiguo |
| GET | `/api/cobros/por-pagar/{aseguradora_id}` | Cuotas por girar y saldos a favor, con recibido, girado, pendiente, comisión y neto |
| POST | `/api/cobros/giros` | `{aseguradora_id, fecha, medio, referencia, observacion, todo, cuotas: [{cuota_id, valor?}]}` → 201 comprobante; 409 `giro_sin_saldo` |
| GET | `/api/cobros/giros` | `aseguradora`, `pagina`, `tam` (25 por página) |
| GET | `/api/cobros/giros/{id}` | Comprobante: aseguradora y cuenta, cuotas giradas con recibos, primas, comisión, valor, anulación |
| POST | `/api/cobros/giros/{id}/anular` | `{motivo}`. `giros.anular`; 409 si ya está anulado |
| GET/PUT | `/api/aseguradoras/{id}` | Ganan `gira_neto` (si no viene en el PUT, no cambia) |

Migraciones: `catalogos 0009_aseguradora_gira_neto` y `cobros 0002_giros_aseguradoras`
(reversibles; todo lo recibido por AMER queda pendiente de girar).

## Pendiente de decisión con AMER

- ¿El descuento del giro neto es la comisión **neta** (después de retenciones, supuesto actual) o
  la bruta?
- ¿Cobros puede ver la comisión descontada (hoy sólo el Administrador, por HU-020) o los giros a
  aseguradoras que giran neto los registra sólo el Administrador?
- Saldo a favor por recibo anulado después de girar: ¿se descuenta del giro siguiente (actual) o se
  pide la devolución a la aseguradora?
- ¿Los giros pasan por aprobación antes de salir? ¿Se necesita un archivo para el banco?
- Formato del consecutivo (`GA-000001`).

## Hecho cuando

- [x] Unitarias: saldo y detalle, exclusión de pagos directos y `sin_dato`, giro parcial, todo,
  reparto entre aplicaciones, validaciones, otra aseguradora, giro neto, comisión oculta sin
  `comisiones.ver`, saldo a favor, anulación (también después de descontar un saldo a favor),
  restricciones, endpoints, matriz de permisos y migración de ida y vuelta.
- [x] Vitest: pestañas, resumen e historial, selección con valor parcial, todo neto con saldo a
  favor, comprobante, anulación e interruptor «Gira neto de comisión».
- [x] E2E `e2e/specs/hu-035-por-pagar-aseguradoras.spec.ts`: un `test()` por escenario de la spec.
