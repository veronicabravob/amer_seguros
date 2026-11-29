## Context

- HU-033 dejó `PagoCobro` (inmutable) con `recibido_por` (`amer`, `aseguradora`, `sin_dato`) y
  `medio`, `AplicacionPago(pago, cuota, valor)` y `Cuota.valor_pagado` desnormalizado (= Σ de sus
  aplicaciones, sólo lo escribe `apps/polizas/cuotas.py`). El design D12 de HU-033 fija el modelo de
  la épica: `PagoCobro *─0..1 ReciboCaja *─0..1 CuadreCaja`, y deja abiertas tres decisiones para
  esta HU: cómo se revierte un pago inmutable, el formato del consecutivo y los permisos.
- HU-035 (lo adeudado a cada aseguradora = Σ `AplicacionPago.valor` de pagos con `recibido_por =
  amer` − lo girado), HU-036 (comisión causada proporcional a `Cuota.valor_pagado`) y HU-037
  (comisión del vendedor por lo aplicado en el periodo) calculan desde las aplicaciones.
- Las sedes (HU-007) son pocas (Duitama principal, Tunja, Sogamoso); cada usuario tiene sede
  (HU-019) y la póliza también (opcional).

## Goals / Non-Goals

**Goals:** recibo por pago recibido por AMER (CA-1), nunca por pago directo a la aseguradora
(CA-2), cuadre de caja por sede y día (CA-3), anulación con reverso consistente con las HU
siguientes (CA-4), impresión, permisos, bitácora y la página Recibos y caja.

**Non-Goals:** un recibo que agrupe pagos de varias pólizas en un solo registro desde la interfaz
(el modelo lo admite; hoy cada pago emite su recibo), numeración DIAN o factura electrónica (un
recibo de caja no es factura), PDF generado en el servidor, reapertura de un cuadre cerrado,
arqueo por denominación de billetes, giros a aseguradoras (HU-035).

## Decisions

### D1 — Modelos en `apps.cobros`

- `ReciboCaja(ModeloAuditable)`: `sede` (PROTECT), `consecutivo` (entero), `numero` (texto único),
  `fecha` (de emisión, indexada), `cliente` (tomador de la póliza, PROTECT), `valor`, `medio`
  (las opciones de `PagoCobro.Medio`), `referencia`, `estado` (`emitido`, `anulado`),
  `motivo_anulacion`, `anulado_en`, `anulado_por`, `cuadre` (FK nula a `CuadreCaja`, el cuadre en
  que entró) y `cuadre_anulacion` (FK nula, el cuadre que descontó una anulación posterior a su
  cierre). Únicos: (`sede`, `consecutivo`) y `numero`.
- `CuadreCaja(ModeloAuditable)`: `sede`, `fecha`, `efectivo_esperado`, `efectivo_contado`,
  `diferencia`, `total_recibido`, `total_anulado`, `totales` (JSON por medio: recibido, anulado,
  neto, recibos), `observacion`. Único (`sede`, `fecha`).
- `PagoCobro.recibo` (FK nula, PROTECT, `related_name="pagos"`) y `PagoCobro.reversa_de`
  (OneToOne nulo a sí mismo, `related_name="reverso"`), en la migración polizas 0013 que depende
  de cobros 0001. `apps.cobros` no importa modelos de pólizas en sus migraciones: no hay ciclo.

### D2 — Consecutivo por sede

`numero = "RC{sede.pk:02d}-{consecutivo:06d}"` (`RC01-000042`). El consecutivo es
`máx(consecutivo de la sede) + 1` calculado con la fila de la sede bloqueada
(`select_for_update`), así dos cajeros de la misma sede no obtienen el mismo número; la restricción
única es la red de seguridad. Los recibos anulados conservan su número (no se reutiliza). El
prefijo por id y no por nombre evita choques entre sedes con iniciales iguales y no cambia si la
sede se renombra. Revisable con AMER si quiere otro formato (sólo cambia la presentación).

### D3 — Sede del recibo

La de quien registra el pago (es la caja física donde entró el dinero); si la cuenta no tiene sede,
la de la póliza; si tampoco, la sede principal. Sin sedes → 409 `sin_sede`.

### D4 — Emisión (CA-1, CA-2)

`polizas.cobros.registrar_pago`, en la misma transacción: si `recibido_por = amer`, emite el
recibo (fecha de hoy, cliente = tomador, valor, medio y referencia del pago) **antes** de guardar el
pago, porque el pago es inmutable y nace con su `recibo`. Con `aseguradora` (y `sin_dato`, que la
API no acepta) no hay recibo ni entra a la caja. El `PagoOut` gana `recibo_id` y `recibo_numero`;
la SPA muestra en el modal «Se emitió el recibo RC01-000001 · Ver e imprimir recibo». Un pago
emite un recibo; agrupar varios pagos del mismo cliente en uno queda para cuando exista el pago de
varias pólizas a la vez (el modelo ya lo soporta: `recibo.pagos`).

### D5 — Anulación con pago de reverso (CA-4)

Alternativas: (a) `PagoCobro.anulado_por` — exige editar un registro inmutable o una tabla aparte
que todas las sumas tendrían que excluir (HU-035/036/037 y las de HU-029/033); (b) **pago de
reverso** — elegida. Al anular:

1. El recibo pasa a `anulado` con `motivo_anulacion` (obligatorio, 10 a 300 caracteres),
   `anulado_en` y `anulado_por`. Sólo se anula un recibo emitido (409 si ya está anulado).
2. Por cada pago del recibo se crea un `PagoCobro` de reverso: `valor = −valor original`,
   `fecha = hoy`, mismos `recibido_por` y `medio`, `reversa_de = original`, sin recibo, referencia
   «Anulación RC01-000001». Por cada aplicación del original se crea una `AplicacionPago` del
   reverso a la **misma cuota** con el valor negativo, y `Cuota.valor_pagado` baja en ese valor.
3. Integridad: restricción en la base `(reversa_de nulo y valor > 0) o (reversa_de no nulo y valor
   < 0)`; `AplicacionPago.valor ≠ 0`; un pago tiene a lo más un reverso (OneToOne) y un reverso no
   se revierte.

Consecuencias: `Σ PagoCobro.valor` (pagado de HU-029, `con_cobro_pendiente`), `Σ
AplicacionPago.valor` por cuota (= `valor_pagado`), lo adeudado a la aseguradora en HU-035 (el
reverso también es `recibido_por = amer`) y la comisión causada de HU-036 quedan netos sin filtrar
nada. Para HU-037 el reverso cae en el periodo de la anulación (su `fecha`), no en el del pago: lo
ya liquidado no se reabre, se descuenta en la liquidación siguiente. Si HU-035 ya giró la cuota,
lo girado supera lo adeudado y queda saldo a favor con la aseguradora (lo resuelve HU-035).

`cuotas.sincronizar` conserva toda cuota **con aplicaciones** aunque su `valor_pagado` haya vuelto
a cero (la FK de la aplicación es `RESTRICT` y la cuota guarda la historia del pago revertido);
sólo se regeneran las cuotas sin aplicaciones. La bitácora de cobro de la póliza muestra el reverso
(«Anulación de pago −$ X · recibo RC01-000001 · motivo») y el pago original marcado «Anulado».

### D6 — Caja en curso y cuadre (CA-3)

- **Caja en curso** de una sede (no se guarda; es el cuadre «Abierto»): los recibos de la sede sin
  cuadre (emitidos y anulados antes del cierre) y las **anulaciones pendientes**: recibos anulados
  cuyo cuadre ya está cerrado y que ningún cuadre ha descontado (`cuadre_anulacion` nulo).
- Totales por medio: recibido = Σ recibos emitidos sin cuadre; anulado = Σ anulaciones pendientes;
  neto = recibido − anulado. Un recibo anulado antes del cierre no suma ni resta (se lista
  tachado). Efectivo esperado = neto en efectivo.
- **Cerrar** (`POST /api/cobros/caja/cerrar`): sede (por omisión la del usuario), efectivo
  contado (≥ 0) y observación (obligatoria si hay diferencia). Crea `CuadreCaja` con fecha de hoy
  y el resumen congelado, asigna `cuadre` a los recibos sin cuadre y `cuadre_anulacion` a las
  anulaciones pendientes. Diferencia = contado − esperado (positiva: sobrante; negativa:
  faltante). Errores 409: caja sin movimientos (`caja_sin_movimientos`) o la caja de la sede ya
  se cerró hoy (`caja_cerrada_hoy`; lo que se reciba después queda para el cuadre siguiente).
- Como el cierre toma todo lo pendiente, un día sin cierre se cuadra con el siguiente; no hay
  cuadres abiertos huérfanos.

### D7 — Permisos

- Emitir: `cobros.registrar` (va con el pago). Ver recibos, su detalle e imprimirlos: `cobros.ver`
  (el asesor puede reimprimir el recibo de su cliente).
- `caja.cuadrar` (nueva; Administrador y Cobros): ver la caja en curso, cerrarla y ver los
  cuadres. Cualquier sede (la agencia es pequeña y la caja la puede cerrar otra persona de Cobros).
- `caja.anular` (nueva; Administrador): anular un recibo. Separa quien recibe el dinero de quien
  puede deshacer el recibo. Decisión revisable con AMER (si Cobros debe poder anular, se agrega
  su perfil a la acción).

### D8 — Bitácora

`registrar_evento` sobre `cobros.ReciboCaja`: `crear` «Emitió el recibo RC01-000001 por $ X»,
`cambiar_estado` «Anuló el recibo RC01-000001: motivo» (con los reversos y el saldo); sobre
`cobros.CuadreCaja`: `crear` «Cerró la caja de Duitama del dd/mm/aaaa · diferencia $ X». La
anulación deja además en la póliza «Anuló el pago de $ X (recibo RC01-000001) · saldo $ Y».

### D9 — API (`/api/cobros`)

`GET /recibos` (q: número, cliente o documento, póliza; estado; sede; desde/hasta; 25 por página),
`GET /recibos/{id}` (con sede, cliente, pagos, póliza, aseguradora, ramo, cuotas abonadas, estado,
anulación y cuadre), `POST /recibos/{id}/anular`, `GET /caja?sede=` (caja en curso: recibos,
anulaciones pendientes, totales por medio, esperado, si ya se cerró hoy, sedes), `POST
/caja/cerrar`, `GET /cuadres?sede=` (paginado) y `GET /cuadres/{id}`.

### D10 — SPA

- `/cobros` gana pestañas navegables: Por cobrar (`/cobros`) y Recibos y caja
  (`/cobros/recibos`); Por pagar a aseguradoras y Comisiones por cobrar siguen como marcadores.
- Recibos y caja: `.pagehd` → pestañas → tarjeta «Caja en curso» (selector de sede, totales por
  medio, efectivo esperado, «Cerrar caja» con modal de efectivo contado y diferencia en vivo) y
  «Cuadres cerrados» lado a lado (`.det-grid`, sólo con `caja.cuadrar`) → `.toolbar` (buscador,
  chips Todos/Emitidos/Anulados, sede, fechas) → tabla `.tbl` → `.pager`. Sin desplazamiento
  horizontal a 1280 px.
- `/cobros/recibos/:id` y `/cobros/cuadres/:id`: detalle con «Imprimir» (`window.print()`); la
  hoja `@media print` oculta el marco de la aplicación y los botones, y el recibo anulado se
  imprime con la marca «ANULADO» y su motivo.

## Risks / Trade-offs

- [Una cuota cuyo pago se revirtió queda con aplicaciones que suman cero y no se regenera si cambia
  la periodicidad] → conserva su valor y su vencimiento, sigue cobrándose y la suma del plan sigue
  siendo el total; es el precio de no borrar la historia.
- [El cuadre cerrado no se reabre] → un error de conteo se explica en la observación; un recibo
  equivocado se anula y la anulación entra en el cuadre siguiente.
- [Formato del consecutivo y quién anula son supuestos] → D2 y D7 documentan la alternativa; cambiar
  cualquiera no requiere migrar datos.
- [Un día sin cierre se suma al siguiente] → la caja en curso muestra la fecha de cada recibo y la
  del más antiguo sin cuadrar.

## Migration Plan

1. `migrate` (cobros 0001 crea `ReciboCaja` y `CuadreCaja`; polizas 0013 agrega `PagoCobro.recibo`,
   `PagoCobro.reversa_de`, la restricción de signo del pago y la de aplicación distinta de cero).
   Los pagos existentes quedan sin recibo: no se emiten recibos retroactivos.
2. Reversa: `migrate polizas 0012` y `migrate cobros zero` (se pierden recibos, cuadres y los
   vínculos; los reversos ya creados quedarían como pagos negativos, por eso la reversa sólo es
   segura antes de anular recibos en producción).
