# HU-034 — Recibos de caja y cuadre de caja

|  |  |
|---|---|
| **Estado** | **Implementada** (2026-11-29, cambio `openspec/changes/archive/2026-11-29-hu-034-recibos-cuadre-caja`) |
| **Épica** | E10 — Cobros |
| **Prioridad** | Must |
| **Depende de** | HU-033 (cuotas, `PagoCobro.recibido_por`, `AplicacionPago`), HU-007 (sedes), HU-020 |
| **Habilita** | HU-035 (lo adeudado a la aseguradora sale de los pagos recibidos por AMER, netos de reversos) |

## Historia

**Como** persona de Cobros que recibe dinero en la oficina
**quiero** emitir un recibo por cada pago que recibe AMER y cuadrar la caja al final del día
**para** que el efectivo y las transferencias recibidas cuadren con los recibos y se sepa qué se
debe girar a cada aseguradora.

## Alcance (modelo de datos: design D12 de HU-033; decisiones en el design de HU-034)

- `ReciboCaja` (en `apps.cobros`): consecutivo por sede (`RC01-000042`, único, nunca reutilizado),
  fecha, sede, cliente (tomador), valor, medio, referencia, estado (Emitido, Anulado + motivo,
  fecha y usuario), `cuadre` (nulo hasta cerrar la caja) y `cuadre_anulacion` (el cuadre que
  descontó una anulación posterior a su cierre).
- `PagoCobro.recibo` (FK nula): el pago recibido por AMER nace con su recibo; los pagos recibidos
  por la aseguradora directo **nunca** llevan recibo. `PagoCobro.reversa_de`: el pago de reverso
  de un recibo anulado.
- `CuadreCaja`: sede, fecha (uno por sede y día), totales por medio congelados, efectivo
  esperado, contado, diferencia y observación. La caja «Abierta» es la caja en curso (no se
  guarda); el cuadre guardado está Cerrado.
- Pestaña «Recibos y caja» en `/cobros`, recibo imprimible (`/cobros/recibos/:id`) y cuadre
  imprimible (`/cobros/cuadres/:id`). La impresión es la del navegador (también «Guardar como
  PDF»); no hay PDF generado en el servidor.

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

## Reglas (decididas en el design de HU-034)

- RN-1 — **Reverso** (D5): anular crea por cada pago del recibo un `PagoCobro` con el valor en
  negativo (`reversa_de` = el original, fecha de la anulación) y aplicaciones negativas a las
  mismas cuotas; `Cuota.valor_pagado` baja en lo mismo. Toda suma sobre pagos o aplicaciones
  queda neta (HU-035, HU-036 y HU-037 no filtran nada). Restricción en la base: pago normal > 0,
  reverso < 0; aplicación ≠ 0.
- RN-2 — **Consecutivo** (D2): `RC{id de la sede, 2 dígitos}-{consecutivo, 6 dígitos}`,
  calculado con la sede bloqueada. Sede del recibo (D3): la de quien registra; si no tiene, la de
  la póliza; si no, la principal.
- RN-3 — **Cuadre** (D6): la caja en curso son los recibos de la sede sin cuadre y las anulaciones
  de recibos ya cuadrados aún no descontadas. Efectivo esperado = neto en efectivo. Diferencia =
  contado − esperado; con diferencia, la observación es obligatoria. Una caja por sede y día; un
  día sin cierre se cuadra con el siguiente. Un cuadre cerrado no se reabre.
- RN-4 — **Permisos** (D7): emitir va con `cobros.registrar`; ver e imprimir recibos,
  `cobros.ver`; `caja.cuadrar` (Administrador y Cobros) ve y cierra la caja de cualquier sede;
  `caja.anular` (sólo Administrador) anula recibos.
- RN-5 — **Bitácora** (D8): «Emitió el recibo…», «Anuló el recibo…: motivo», «Cerró la caja de
  … · diferencia …»; la anulación deja además en la póliza «Anuló el pago de $ X (recibo …)».

## Datos y API (Django Ninja)

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/api/polizas/{id}/pagos` | Con `recibido_por = amer` emite el recibo; `PagoOut` trae `recibo_id`, `recibo_numero`, `reversa_de_id` y `anulado` |
| GET | `/api/cobros/recibos` | `q` (número, cliente, documento, póliza), `estado` (emitido/anulado), `sede`, `desde`, `hasta`, `pagina`, `tam` |
| GET | `/api/cobros/recibos/{id}` | Recibo imprimible: sede, cliente, pagos con póliza, aseguradora, ramo y cuotas abonadas |
| POST | `/api/cobros/recibos/{id}/anular` | `{motivo}` (≥ 10 caracteres). `caja.anular`; 409 si ya está anulado |
| GET | `/api/cobros/caja?sede=` | Caja en curso: recibos, anulaciones pendientes, totales por medio, efectivo esperado |
| POST | `/api/cobros/caja/cerrar` | `{sede_id, efectivo_contado, observacion}`. 409 sin movimientos o ya cerrada hoy |
| GET | `/api/cobros/cuadres`, `/api/cobros/cuadres/{id}` | Cuadres cerrados (paginado) y su detalle |

Migraciones: `cobros 0001_recibos_cuadre_caja` y `polizas 0013_recibo_y_reverso_de_pagos`
(reversibles; los pagos anteriores quedan sin recibo, no se emiten recibos retroactivos).

## Pendiente de decisión con AMER

- Formato del consecutivo (`RC01-000042`) y si cada sede quiere un prefijo propio.
- Si el perfil Cobros también puede anular recibos (hoy sólo el Administrador).
- Si un recibo debe agrupar pagos de varias pólizas del mismo cliente en una sola operación (el
  modelo lo soporta; hoy cada pago emite su recibo).

## Hecho cuando

- [x] Unitarias: emisión con consecutivo por sede, sin recibo para la aseguradora, anulación con
  reverso (saldo, `valor_pagado` = Σ aplicaciones, doble anulación, regeneración de cuotas),
  cuadre con faltante, una caja por día, anulación después del cierre en el cuadre siguiente,
  listado, endpoints, matriz de permisos y migración de ida y vuelta.
- [x] Vitest: Recibos y caja, cierre con diferencia en vivo, recibo, anulación, cuadre y modal de
  pago con el recibo.
- [x] E2E `e2e/specs/hu-034-recibos-cuadre-caja.spec.ts`: un `test()` por escenario de la spec.
