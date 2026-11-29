## Context

- HU-033 dejó `PagoCobro` (inmutable) con `recibido_por` (`amer`, `aseguradora`, `sin_dato`),
  `AplicacionPago(pago, cuota, valor)` y `Cuota.valor_pagado` (= Σ aplicaciones). D12 de HU-033
  fija lo de esta HU: lo adeudado = Σ `AplicacionPago.valor` de pagos `amer` − lo girado;
  `GiroAseguradora` y `DetalleGiro` (FK a `AplicacionPago`); opción `Aseguradora.gira_neto`.
- HU-034 (D5): anular un recibo crea un pago de reverso `amer` con aplicaciones negativas a las
  mismas cuotas, así que las sumas ya son netas. Su HU deja abierto qué pasa si la cuota ya se giró.
- HU-039 (D2): lo pagado en el sistema anterior es un pago `sin_dato` («Pagado en el sistema
  anterior»); no genera deuda con la aseguradora.
- HU-036 (D12): la comisión se causa al pagarse la cuota, `comision_neta × pagado / total_pagar`;
  si la aseguradora gira neto, el giro cuenta como comisión cobrada.

**Goals:** CA-1 a CA-4 de la HU: saldo por aseguradora con detalle por cuota, exclusión de pagos
directos y `sin_dato`, giros parciales o de todo lo pendiente, giro neto de comisión, recibo
anulado después de girar, comprobante imprimible, permisos y bitácora.

**Non-Goals:** flujo de aprobación de giros, conciliación bancaria, archivo plano para el banco,
devolución en dinero de un saldo a favor (se descuenta del giro siguiente), comisiones por cobrar
(HU-036), giros de pagos `sin_dato`.

## Decisions

### D1 — Modelos

En `apps.cobros` (migración 0002, depende de `polizas 0013`; pólizas no depende de ella, no hay
ciclo):

- `GiroAseguradora(ModeloAuditable)`: `consecutivo` (único) y `numero` `GA-000001` (único),
  `aseguradora` (PROTECT), `fecha`, `medio` (transferencia, consignación, cheque, efectivo, otro),
  `referencia` (obligatoria), `observacion`, `gira_neto` (copia de la aseguradora al registrar),
  `total_primas`, `total_comision`, `valor` (= primas − comisión, lo que sale del banco),
  `estado` (`registrado`, `anulado`), `motivo_anulacion`, `anulado_en`, `anulado_por`.
- `DetalleGiro`: `giro` (CASCADE), `aplicacion` (PROTECT a `polizas.AplicacionPago`,
  `related_name="detalles_giro"`), `valor` (≠ 0; negativo cuando descuenta un saldo a favor) y
  `comision`. Único (`giro`, `aplicacion`).
- `Aseguradora.gira_neto` (booleano, por omisión falso; catalogos 0009).

Consecutivo global (no por sede: el giro lo hace la agencia), calculado como máximo + 1 dentro de
la transacción con la aseguradora bloqueada; la restricción única es la red de seguridad.

### D2 — Lo adeudado (CA-1, CA-2)

- La unidad es la **aplicación** de un pago con `recibido_por = amer`:
  `pendiente = valor − Σ DetalleGiro.valor de giros registrados`. Las aplicaciones de reverso
  (negativas) entran igual: por eso todo queda neto sin filtrar nada.
- `recibido_por = aseguradora` y `sin_dato` nunca entran (filtro positivo sobre `amer`): los
  pagos directos y los de la importación (HU-039) no crean deuda.
- Para mostrar se agrupa **por cuota**: recibido por AMER, girado y pendiente de la cuota. Se listan
  las cuotas con pendiente distinto de cero; las de pendiente negativo son **saldo a favor**.
- Pólizas canceladas incluidas: el dinero se recibió y es de la aseguradora. Sin alcance por
  perfil (sólo Administrador y Cobros tienen la acción, D7).
- Resumen por aseguradora (las que alguna vez recibieron por AMER): recibido, girado, saldo
  (= recibido − girado), cuotas por girar (pendiente > 0), fecha del pago más antiguo por girar,
  comisión estimada y neto a girar si gira neto. Orden: mayor saldo primero.

### D3 — Registrar un giro (CA-3)

`POST /api/cobros/giros` con aseguradora, fecha (≤ hoy, por omisión hoy), medio, referencia
(obligatoria), observación y `todo` o una lista de `{cuota_id, valor?}`.

- `todo`: todas las cuotas con pendiente por su pendiente.
- Selección: cada cuota debe ser de la aseguradora y tener pendiente > 0; el valor es opcional
  (por omisión todo su pendiente) y debe ser mayor que cero y no mayor que su pendiente (giro
  parcial).
- **Siempre** se incluyen las cuotas con pendiente ≤ 0 de la aseguradora (saldos a favor y
  aplicaciones que se anulan entre sí): el saldo a favor se descuenta del giro (D5).
- Reparto dentro de la cuota en `DetalleGiro`: primero las aplicaciones negativas completas y
  luego las positivas de la más antigua a la más nueva hasta cubrir el valor. Así cada aplicación
  nunca recibe más de su pendiente y nada se gira dos veces.
- El total de primas del giro debe ser mayor que cero (409 `giro_sin_saldo`); sin cuotas y sin
  `todo`, 422. La aseguradora se bloquea (`select_for_update`) mientras se calcula y se guarda.

### D4 — Giro neto de comisión (CA-4)

- `Aseguradora.gira_neto` se configura en Configuración → Aseguradoras (interruptor «Gira neto de
  comisión», `aseguradoras.gestionar`). El giro copia el valor al registrarse.
- Comisión de cada detalle = `comision_neta × valor / total_pagar` de la póliza, redondeada al
  peso (mitad hacia arriba); 0 si la póliza no tiene total. Se usa la comisión **neta** (después de
  retenciones, la que AMER efectivamente recibe; D12 de HU-033 para HU-036).
  `valor del giro = primas − comisión`.
- La comisión queda en `DetalleGiro.comision`: HU-036 la cuenta como comisión cobrada de esa cuota
  (por la aseguradora y el giro), sin una tabla aparte. Un detalle negativo lleva comisión negativa.
- La pantalla muestra la comisión estimada y el neto antes de confirmar.

### D5 — Recibo anulado después de girar

El reverso de HU-034 deja una aplicación negativa en la cuota; si la original ya se giró, la cuota
queda con pendiente negativo = **saldo a favor de AMER**. Se muestra en el detalle («Saldo a
favor · se descuenta en el próximo giro») y en el resumen (saldo negativo si no hay nada más). El
giro siguiente a esa aseguradora lo incluye siempre (D3) y su valor baja en lo mismo. Si el saldo
total de la aseguradora es ≤ 0 no se puede girar hasta que AMER reciba más. Alternativa descartada:
pedir la devolución a la aseguradora (otro flujo, sin soporte en el modelo); se pregunta a AMER.
Si la original no se había girado, original y reverso suman cero y la cuota no se lista; el giro
siguiente los salda juntos (detalles +X y −X) para no dejar pendientes fantasma.

### D6 — Anular un giro

`POST /api/cobros/giros/{id}/anular` con motivo (10 a 300 caracteres), sólo `giros.anular`
(Administrador): estado Anulado; sus detalles dejan de contar como girado y las cuotas vuelven a
quedar pendientes. 409 si ya está anulado. Cubre el giro registrado por error o devuelto por el
banco; el giro no se edita.

### D7 — Permisos

- `giros.registrar` (Administrador y Cobros): ver Por pagar a aseguradoras, el detalle, el
  historial y el comprobante, y registrar giros. La pestaña sólo aparece con la acción; el asesor
  comercial (que tiene `cobros.ver`) no ve lo adeudado a las aseguradoras.
- `giros.anular` (Administrador): separa quien gira de quien puede deshacerlo (como `caja.anular`).
- **Comisión y HU-020 RN-2** («Comisiones sólo para el Administrador»): los valores de comisión
  (por cuota, totales y `total_comision` del giro) sólo los entrega el API a quien tiene
  `comisiones.ver`; los demás reciben `null` y la interfaz oculta esas filas y columnas. Cobros
  sí recibe el **neto** de cada cuota y el valor del giro, porque es lo que transfiere (la
  comisión se puede deducir de primas − valor; se acepta porque sin el neto no se puede girar).
  Alternativa descartada: que sólo el Administrador registre giros de aseguradoras que giran
  neto. Se pregunta a AMER.

### D8 — Bitácora

`registrar_evento` sobre `cobros.GiroAseguradora`: `crear` «Registró el giro GA-000001 a
<aseguradora> por $ X (N cuotas)» con primas, comisión, saldo a favor descontado y referencia;
`cambiar_estado` «Anuló el giro GA-000001: motivo». El cambio de `gira_neto` queda en la edición
de la aseguradora (HU-004).

### D9 — API (`/api/cobros`)

`GET /por-pagar` (resumen por aseguradora y totales), `GET /por-pagar/{aseguradora_id}`
(aseguradora, cuotas pendientes y saldos a favor, totales), `POST /giros` (201 con el
comprobante), `GET /giros?aseguradora=&pagina=` (paginado, 25), `GET /giros/{id}` (comprobante con
las cuotas giradas) y `POST /giros/{id}/anular`. `AseguradoraIn/Out` ganan `gira_neto` (opcional en
la entrada: si no viene, no cambia).

### D10 — SPA

- `CobrosTabs`: «Por pagar a aseguradoras» (`/cobros/por-pagar`) navega si hay `giros.registrar`;
  si no, no se muestra. Comisiones por cobrar sigue como marcador.
- `/cobros/por-pagar`: `.pagehd` → pestañas → tarjeta «Saldos por aseguradora» (tabla `.tbl` con
  recibido, girado, saldo, cuotas, desde, «Gira neto») → «Giros registrados» (filtro por
  aseguradora, tabla y `.pager`).
- `/cobros/por-pagar/:aseguradoraId`: volver, encabezado con saldo y datos bancarios, tabla de
  cuotas con casillas y valor a girar editable (parcial), saldos a favor marcados «Se descuenta»,
  barra con el total seleccionado, «Registrar giro» y «Girar todo lo pendiente»; modal con fecha,
  medio, referencia, observación, primas, comisión, saldo a favor y valor del giro.
- `/cobros/giros/:id`: comprobante imprimible (`window.print()`, `@media print` existente) con la
  marca «ANULADO» si aplica y «Anular giro» con `giros.anular`.
- Sin desplazamiento horizontal a 1280 px.

## Risks / Trade-offs

- [Lista de cuotas por aseguradora sin paginar] → sólo pagos recibidos por AMER desde HU-033, pocos
  cientos; el resumen sí es agregado. Si crece, se pagina el detalle.
- [Redondeo de la comisión por detalle] → diferencias de un peso frente a la comisión total de la
  póliza; HU-036 concilia contra la causada.
- [El saldo a favor se descuenta sin pedir confirmación] → se muestra en el modal y en el
  comprobante; anular el giro lo devuelve a pendiente.
- [Comisión neta como descuento] → supuesto; si AMER descuenta la comisión bruta se cambia la
  fórmula (sin migrar datos: los giros guardan su comisión).

## Migration Plan

1. `migrate` (catalogos 0009 agrega `gira_neto` en falso; cobros 0002 crea los giros). No hay
   datos que transformar: todo lo recibido por AMER queda pendiente de girar.
2. Reversa: `migrate cobros 0001` y `migrate catalogos 0008` (se pierden los giros registrados).
