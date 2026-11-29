## Context

- HU-033 (`apps/polizas/cuotas.py`) generó el plan de todas las pólizas importadas: la
  periodicidad del origen (Anual 1.046, Mensual 38, Trimestral 1) y ningún pago. El estado de
  cartera del origen nunca crea pagos (HU-033 D9).
- `PagoCobro` es inmutable (`RegistroInmutable`), con `recibido_por` amer / aseguradora /
  `sin_dato`; los usuarios sólo registran amer o aseguradora (`cobros.RECIBIDO_VALIDO`).
  `AplicacionPago` reparte el pago entre cuotas (`RESTRICT` sobre la cuota) y `Cuota.valor_pagado`
  es su suma desnormalizada (D6 de HU-033).
- D12 de HU-033: sólo los pagos `amer` llevan recibo (HU-034); la deuda con la aseguradora es la de
  los pagos `amer` (HU-035); la comisión se causa al pagarse la cuota (HU-036).
- El listado real: 75 filas, 53 pólizas, todas cruzan con una póliza importada por número; `n/N`
  1/1 (48), 1/2–2/2, 1/10…10/10, 1/12…12/12 y un `/0`; `NÚMERO ANEXO` siempre vacío; el saldo de la
  oficina coincide con la prima del pago en todas las filas.

**Goals:** que Por cobrar muestre exactamente el listado; trazable y reconciliable; sin tocar lo
creado o pagado en la aplicación; cambios concentrados en `apps/importacion`.

**Non-Goals:** importar los pagos históricos uno por uno (el origen no los exporta), las gestiones
o compromisos de pago del origen como `GestionCobro`, los pagos de anexos, mostrar en pantalla las
observaciones del pago (quedan en la actividad de la póliza).

## Decisions

### D1 — El listado es la verdad; cruce por número

Cada fila cruza con una póliza **importada** (`RegistroImportado` fuente `polizas`) por número
normalizado, también por el «Número en el origen» de las que la importación renombró con sufijo
« (2)». Si hay varias, se desempata por aseguradora y luego por inicio de vigencia; si sigue
habiendo varias es un error y ninguna de ellas se da por pagada. Una fila con `NÚMERO ANEXO` se
reporta y no se importa (no hay ninguna). Las pólizas creadas en la aplicación nunca se buscan ni
se tocan.

### D2 — "Pagado en el sistema anterior" = un pago `sin_dato` por póliza

Lo que el sistema anterior ya cobró se registra como **un** `PagoCobro` por póliza con
`recibido_por = sin_dato`, medio «Otro», referencia «Pagado en el sistema anterior», fecha de la
importación y autor la cuenta que importa, aplicado a las cuotas con `cuotas.aplicar` (así
`Cuota.valor_pagado` sigue siendo la suma de sus `AplicacionPago`).

- Es la combinación que ningún usuario puede crear (la app no acepta `sin_dato`), así que
  identifica sin ambigüedad lo que dejó la importación: `cartera.pagos_del_sistema_anterior()`.
- `sin_dato` es la regla de D12 para todo lo que no se sabe quién recibió: no lleva recibo
  (HU-034), no genera deuda con la aseguradora (HU-035). **HU-036 y HU-037 deben excluir también
  estos pagos**: su comisión ya se liquidó en el sistema anterior.
- Alternativas descartadas: una marca nueva en `Cuota` (`pagada_en_origen`) — migración en
  `polizas`, que otra rama está cambiando, y dos maneras de estar pagada; dejar las cuotas pagadas
  sin pago (escribir `valor_pagado` a mano) — rompe la regla de HU-033 de que `valor_pagado` es la
  suma de las aplicaciones y no deja rastro; un pago por cuota — 1.800 registros sin información
  extra.

### D3 — Plan del origen (`n/N`)

- `N` es el número de cuotas del plan. Si la periodicidad de la póliza ya da `N` cuotas
  (`cuotas.numero_de_cuotas`) se conserva; si no, la primera de Única, Anual, Semestral,
  Trimestral, Bimestral, Mensual que dé `N` (`forma_pago` con `cuotas.forma_para`). Si ninguna da
  `N` (10 cuotas en 12 meses) queda la más cercana y el plan de `N` cuotas del origen, con aviso.
- Cuota listada `n`: valor = `PRIMA TOTAL DEL PAGO` (o el saldo si falta o es menor), pagado =
  valor − `SALDO PENDIENTE OFICINA`, vence en `FECHA LÍMITE DE PAGO`.
- Cuotas no listadas: se reparte `total_pagar − Σ listadas` (`cuotas.repartir`) y quedan pagadas.
  Vencen a intervalos de `meses de vigencia / N` desde la primera listada con fecha (sin ninguna,
  el plan de HU-033).
- Si todas las cuotas están listadas y suman menos que el total, la diferencia va en la primera
  listada como pagada en el sistema anterior (aviso). Si suman más, se conserva el saldo del
  origen (aviso). `VALOR PRIMA TOTAL` distinto de `total_pagar` se reporta; la prima no cambia.
- `/0` o un número de pago ilegible en la única fila de la póliza → cuota única (aviso); con varias
  filas, o `N` distintos, o `n` repetidos, o sin saldo → error y la póliza no se ajusta (tampoco se
  da por pagada).
- Las cuotas se ajustan en su sitio por número (se actualizan, se crean las que faltan y se borran
  las de número mayor que `N`), sin pasar por `sincronizar`, porque el plan del origen no siempre es
  el de una periodicidad.

### D4 — Reconciliación e idempotencia

- Por póliza se calcula el estado deseado (periodicidad y `(número, vencimiento, valor, pagado)`
  de cada cuota, y el valor del pago del sistema anterior). Si ya es el actual, no se escribe nada
  (ni bitácora).
- Si no, se borra **sólo** el pago del sistema anterior de la póliza (`QuerySet.delete`, que no
  pasa por `RegistroInmutable.delete`; sus aplicaciones caen en cascada), se recalcula
  `valor_pagado` con las aplicaciones que quedan, se ajustan las cuotas y se registra un pago
  nuevo. Así las cuotas ya no tienen abonos que impidan ajustarlas (la regla de HU-033 de no
  borrar cuotas con pagos se respeta: nunca se borra una cuota con aplicaciones).
- Una póliza del listado con pagos registrados en la aplicación se reporta y no se ajusta. Una
  póliza no listada con pagos de la aplicación los conserva; el pago del sistema anterior cubre
  sólo el resto.
- Con un listado más nuevo: la póliza que sale pasa por D2 (su pago del sistema anterior se
  reemplaza por uno del total); la que entra pasa por D3 (se quita su pago y vuelve a deber).
- Las pólizas canceladas no listadas no se tocan (sus cuotas no se cobran). Sin valor por cobrar,
  nada que pagar.
- Corre después de `importar_excel`: reimportar las pólizas vuelve a fijar la periodicidad del
  origen y puede regenerar las cuotas sin abonos; volver a correr `importar_cartera` lo corrige.

### D5 — Procedencia

Cada fila deja un `RegistroImportado` con la fuente nueva `cartera`, el `IDENTIFICADOR` del pago en
el origen (o `fila-N`), la cuota a la que fue a parar y todas sus columnas (días vencidos, fecha de
compromiso, observaciones…). Los de filas que ya no están en el listado se borran (el evento de
la póliza conserva sus identificadores). Migración `importacion.0002` (sólo cambia las opciones).

### D6 — Actividad de la póliza

Un evento por póliza que cambia, con `tipo = "pago"` (aparece como «Pago» en el historial):

- Listada: «Ajustó la cartera: 2 de 12 cuotas por cobrar · saldo $ X · <observaciones del pago>
  (importado del sistema anterior)», con identificadores, plan, periodicidad y saldo antes/después.
- No listada: «Pagado en el sistema anterior: $ X · saldo $ 0 (importado del sistema anterior)».

## Risks / Trade-offs

- [Borrar un `PagoCobro`] → sólo los de la importación (D2), siempre con evento en la actividad.
  Si HU-034 agrega la anulación de pagos, el reemplazo puede pasar a usarla.
- [Fecha del pago = día de la importación] → el origen no exporta cuándo se pagó; reportes por
  fecha de pago deben excluir `sin_dato` (como recibos y caja).
- [Plan sin periodicidad que lo dé] → si alguien cambia luego la periodicidad, `sincronizar`
  regenera sólo las cuotas sin abonos (las listadas), como en cualquier póliza.
- [Recalcular `valor_pagado` fuera de `cuotas.py`] → es la misma regla (suma de aplicaciones);
  si HU-034 publica una función de reverso, se reemplaza por ella.
