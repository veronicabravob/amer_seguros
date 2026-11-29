## Context

- HU-015 congela en la póliza la comisión de la agencia: `valor_comision` (bruta), las retenciones
  de la aseguradora (`valor_retencion`, `valor_retencion_iva`, `valor_retencion_ica`) y
  `comision_neta` (lo que AMER recibe). HU-018 congela la del vendedor.
- HU-033 (D12) fija el modelo de la épica: la comisión se **causa** cuando la cuota se paga, por
  cualquiera de las dos vías, `comision_neta × pagado / total_pagar`; `PagoComisionAseguradora` y
  `AplicacionComision`; por cobrar = causada − aplicada; el giro neto cuenta como cobrado.
- HU-034 (D5): anular un recibo crea un pago de reverso con aplicaciones negativas a las mismas
  cuotas y el mismo `recibido_por`; las sumas quedan netas sin filtrar nada.
- HU-035 (D4): `DetalleGiro.comision` = la comisión neta descontada en un giro neto, por aplicación,
  redondeada al peso; un detalle negativo (saldo a favor) lleva comisión negativa; un giro anulado
  deja de contar.
- HU-039 (D2): lo pagado en el sistema anterior es un `PagoCobro` `sin_dato` con referencia
  «Pagado en el sistema anterior». La migración 0012 de HU-033 dejó también en `sin_dato` los pagos
  de HU-029 anteriores a las cuotas.

**Goals:** CA-1 a CA-4 de la HU: comisión causada al pagarse la cuota, resumen por aseguradora con
detalle por póliza y cuota, registro (parcial o de todo lo pendiente) y anulación de pagos de
comisiones con comprobante, giros netos contados como cobrados, permisos y bitácora.

**Non-Goals:** liquidación a vendedores (HU-037), conciliación bancaria, facturación electrónica de
la comisión, certificados de retención, devolución de comisión por cancelación o por anexos que
bajan la prima, comisiones de pagos `sin_dato`.

## Decisions

### D1 — Modelos

En `apps.cobros` (migración 0003, depende de cobros 0002 y polizas 0013):

- `PagoComisionAseguradora(ModeloAuditable)`: `consecutivo` (único) y `numero` `PC-000001` (único),
  `aseguradora` (PROTECT, `related_name="pagos_comision"`), `fecha`, `medio` (los mismos de
  `GiroAseguradora.Medio`), `referencia` (obligatoria), `observacion`, `valor` (lo que recibió AMER
  = Σ aplicaciones), `retenciones` (informadas por la aseguradora, ≥ 0, sólo informativas),
  `estado` (`registrado`, `anulado`), `motivo_anulacion`, `anulado_en`, `anulado_por`.
- `AplicacionComision`: `pago` (CASCADE, `related_name="aplicaciones"`), `cuota` (PROTECT a
  `polizas.Cuota`, `related_name="aplicaciones_comision"`), `valor` (≠ 0; negativo cuando
  descuenta un cobrado de más, D5). Único (`pago`, `cuota`).

La unidad es la **cuota** (no la póliza ni la aplicación del pago): la comisión se causa por lo
pagado de cada cuota, la pantalla muestra cuotas y una aplicación por cuota alcanza. Alternativa
descartada: materializar `ComisionCausada`; se **deriva** (D2) porque no hay nada que congelar
que no esté ya congelado en la póliza y en las aplicaciones, y así los reversos y las anulaciones
de giros quedan consistentes sin sincronizar tablas.

### D2 — Comisión causada (CA-1)

- **Pagado que causa** de una cuota = Σ `AplicacionPago.valor` de pagos con `recibido_por` ∈
  {`amer`, `aseguradora`} (los reversos incluidos, en negativo: quedan netos). Filtro positivo:
  `sin_dato` nunca entra.
- Por póliza, con sus cuotas en orden de número y `P_k` = pagado acumulado hasta la cuota k
  (tope `total_pagar`): `causada_k = r(neta × P_k / total) − r(neta × P_{k−1} / total)`, con
  `r` el redondeo al peso de HU-015 (`al_peso`). La suma telescópica es `r(neta × pagado / total)`
  y cuando la póliza está pagada es exactamente `comision_neta`: el residuo del redondeo cae en la
  última cuota pagada, sin diferencias de un peso. Igual para la bruta (`valor_comision`); las
  retenciones causadas son bruta − neta.
- La proporción vive en `apps/comisiones/causacion.py` (`proporcional`, `comision_neta_de`,
  `causada_por_cuota`), que reutiliza `al_peso` y los valores congelados de la liquidación de
  HU-015; el giro neto de HU-035 (`giros.comision_de`) pasa a usar la misma función. No se
  recalculan porcentajes ni retenciones.
- Póliza sin `total_pagar` o sin comisión → causada 0 (no aparece). Pólizas canceladas incluidas:
  la prima pagada causó la comisión.
- Fecha de causación de una cuota = el pago más antiguo que la causa (se muestra como «Pagado
  desde» y da el «pago más antiguo» del resumen).

**Pólizas importadas (HU-039):** lo «Pagado en el sistema anterior» es `sin_dato` y no causa
comisión por cobrar: se supone que esa comisión ya se cobró (o se gestiona) en el sistema anterior.
Los pagos que se registren en la aplicación sobre una póliza importada sí causan comisión, con la
comisión importada (`comision_neta` = comisión del origen). Se pregunta a AMER.

### D3 — Comisión cobrada y saldo (CA-2, CA-3)

- Cobrada de una cuota = Σ `AplicacionComision.valor` de pagos de comisión **registrados** +
  Σ `DetalleGiro.comision` de giros **registrados** cuyas aplicaciones son de esa cuota (HU-035 D4).
  Se cuenta sola: no se pide un pago de comisión por lo retenido en un giro neto. Un giro o un
  pago anulado deja de contar y la cuota vuelve a quedar pendiente.
- Por cobrar = causada − cobrada. Se listan las cuotas con causada o cobrada distinta de cero y
  por cobrar distinto de cero; por cobrar < 0 es **cobrado de más** (D5).
- Resumen por aseguradora (las que tienen causada o cobrada): causada, cobrada (y cuánto de eso
  por giros netos), por cobrar, cuotas por cobrar (> 0) y pago más antiguo por cobrar. Orden: mayor
  saldo primero. Totales generales.
- El redondeo por detalle de los giros (HU-035) puede dejar ± $ 1 frente a la causada; queda a la
  vista como pendiente o cobrado de más de un peso y se salda en el pago siguiente.

### D4 — Registrar un pago de comisiones (CA-3)

`POST /api/cobros/pagos-comision` con aseguradora, fecha (≤ hoy, por omisión hoy), medio,
referencia (obligatoria), retenciones (opcional, ≥ 0), observación y:

- `todo` sin `valor`: todas las cuotas con por cobrar > 0 por su saldo.
- `todo` con `valor` (lo que consignó la aseguradora): se aplica de la cuota con el pago más
  antiguo a la más nueva hasta cubrirlo; mayor que cero y no mayor que el total por cobrar (422).
- `cuotas`: lista de `{cuota_id, valor?}`; cada cuota debe ser de la aseguradora y tener saldo > 0;
  el valor es opcional (por omisión todo su saldo), mayor que cero y no mayor que su saldo.
- **Siempre** se incluyen las cuotas con cobrado de más de la aseguradora como aplicaciones
  negativas (D5). El valor del pago = Σ aplicaciones; debe ser > 0 (409 `pago_comision_sin_saldo`).
- La aseguradora se bloquea (`select_for_update`) mientras se calcula y se guarda; consecutivo
  global máximo + 1 (la restricción única es la red de seguridad).

### D5 — Reversos, giros anulados y cobrado de más

- Recibo anulado **antes** de cobrar la comisión: el reverso baja lo pagado de la cuota y su
  causada; nada más que hacer.
- Recibo anulado **después** de cobrar (por un pago de comisión o porque el giro neto ya la
  retuvo): la causada baja y la cobrada no, la cuota queda en **cobrado de más** (por cobrar < 0).
  El pago de comisión siguiente de esa aseguradora lo descuenta siempre (aplicación negativa),
  igual que HU-035 descuenta el saldo a favor; si el giro siguiente es neto, su detalle negativo
  lleva comisión negativa y la salda solo. Alternativa descartada: pedir a la aseguradora la
  devolución de la comisión (otro flujo); se pregunta a AMER.
- Giro neto anulado: su comisión deja de contar como cobrada; la cuota vuelve a pendiente (y en
  HU-035 a por girar). Pago de comisión anulado: igual.

### D6 — Anular un pago de comisiones

`POST /api/cobros/pagos-comision/{id}/anular` con motivo (10 a 300 caracteres, el mismo validador
de HU-034), sólo `comisiones.anular`: estado Anulado, sus aplicaciones dejan de contar. 409 si ya
está anulado. El pago no se edita.

### D7 — Permisos

- HU-020 RN-2: la comisión sólo la ve quien tiene `comisiones.ver` (hoy sólo el Administrador).
  Toda esta pantalla son valores de comisión, así que no se puede ocultar por columnas: se crean
  `comisiones.cobrar` (ver la pestaña, el detalle, el historial y el comprobante, y registrar
  pagos) y `comisiones.anular` (anular), ambas sólo del **Administrador**. Una prueba de la matriz
  exige que todo perfil con ellas tenga `comisiones.ver`.
- Sin la acción: el API responde `403 sin_permiso` (auditado), la pestaña no aparece y la ruta
  muestra «No tienes permiso». Cobros sigue viendo en HU-035 sólo el neto del giro.
- Alternativa descartada: reutilizar `comisiones.ver` para registrar; separar consultar de
  registrar y de anular sigue el patrón de caja y giros y permite dar a otro perfil sólo la
  consulta si AMER lo pide.

### D8 — Bitácora

`registrar_evento` sobre `cobros.PagoComisionAseguradora`: `crear` «Registró el pago de comisiones
PC-000001 de <aseguradora> por $ X (N cuotas)» con referencia, medio, retenciones, cobrado de más
descontado y cuotas; `cambiar_estado` «Anuló el pago de comisiones PC-000001: motivo».

### D9 — API (`/api/cobros`)

`GET /comisiones-por-cobrar` (resumen y totales), `GET /comisiones-por-cobrar/{aseguradora_id}`
(aseguradora, cuotas con causada bruta/retenciones/neta, cobrada por pagos y por giros, por cobrar,
totales), `POST /pagos-comision` (201 con el comprobante), `GET /pagos-comision?aseguradora=&pagina=`
(paginado, 25), `GET /pagos-comision/{id}` (comprobante con las cuotas) y
`POST /pagos-comision/{id}/anular`. Todo con `comisiones.cobrar` salvo anular.

### D10 — SPA

- `CobrosTabs`: «Comisiones por cobrar» (`/cobros/comisiones`) navega con `comisiones.cobrar`; si no,
  no se muestra (desaparece el marcador).
- `/cobros/comisiones`: `.pagehd` → pestañas → tarjeta «Comisiones por aseguradora» (`.tbl`:
  causada, cobrada con «en giros netos», por cobrar, cuotas, desde) → «Pagos de comisiones
  recibidos» (filtro por aseguradora, tabla y `.pager`).
- `/cobros/comisiones/:aseguradoraId`: volver, KPI (causada, cobrada, por cobrar, cobrado de más),
  tabla por póliza y cuota con casillas y valor editable (parcial), cobrado de más marcado «Se
  descuenta», barra de selección y «Registrar todo lo pendiente»; modal con fecha, medio,
  referencia, retenciones, observación y, en «todo», el valor recibido editable.
- `/cobros/pagos-comision/:id`: comprobante imprimible (`window.print()`, `@media print` de
  HU-034) con la marca «ANULADO» y «Anular pago» con `comisiones.anular`.
- Sin desplazamiento horizontal a 1280 px.

## Risks / Trade-offs

- [La causada se deriva de la póliza actual] → si un anexo cambia la comisión o el total, la
  causada de lo ya pagado cambia y puede quedar cobrado de más o pendiente; es lo correcto para
  conciliar contra la póliza vigente. Si AMER necesita congelarla, se materializa sin cambiar la API.
- [Cálculo en Python sobre todas las cuotas con pagos que causan] → pocos miles de filas; el
  resumen se agrega en memoria. Si crece, se materializa la causada por cuota.
- [Retenciones del pago sólo informativas] → la causada ya es neta de las retenciones de HU-015;
  si la aseguradora retiene distinto, la diferencia queda como pendiente o cobrado de más.
- [`PROTECT` sobre la cuota] → una cuota con comisión aplicada no se borra; la regeneración de
  cuotas ya conserva las que tienen pagos, y la limpieza de la importación borra antes los pagos de
  comisión y los giros.

## Migration Plan

1. `migrate` (cobros 0003 crea las tablas). No hay datos que transformar: lo causado hasta hoy
   queda por cobrar, salvo lo retenido en giros netos, que ya cuenta como cobrado.
2. Reversa: `migrate cobros 0002` (se pierden los pagos de comisiones registrados).
