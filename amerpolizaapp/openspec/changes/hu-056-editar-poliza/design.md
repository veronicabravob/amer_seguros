## Context

La póliza guarda la liquidación congelada (HU-015 RN-3), la comisión congelada del vendedor
(HU-018 D1), la cuenta dueña `asesor` que decide «sus pólizas» (HU-020) y, desde HU-054 D1, el
total vigente = prima inicial + Σ anexos (la inicial se deriva restando). De esos campos leen las
cuotas (`cuotas.sincronizar`, HU-033), la cartera y Por cobrar, los giros a aseguradoras (HU-035,
`DetalleGiro` sobre `AplicacionPago`), las comisiones por cobrar (HU-036, `AplicacionComision`
sobre `Cuota`), la cancelación a prorrata (HU-045) y la renovación (HU-016). La emisión
(`emision.crear_poliza`) ya tiene los validadores de obligatorios, referencias, vendedor asignable
y número único por aseguradora.

## Goals / Non-Goals

**Goals:** corregir cualquier dato de una póliza emitida con las reglas de la emisión, sin perder
pagos ni romper anexos, cuotas, giros o comisiones; dejar rastro campo por campo.

**Non-Goals:** cambiar el tipo de póliza; editar anexos, riesgos, pagos o la cancelación; cambiar
la comisión de anexos ya registrados; editar pólizas en lote.

## Decisions

### D1 — `PATCH /api/polizas/{id}` parcial + `GET /api/polizas/{id}/edicion`

El PATCH recibe sólo los campos que cambian (`exclude_unset`) y se mezclan con los actuales; así
una corrección de vendedor no re-valida (ni re-liquida) lo que no se tocó. El GET devuelve los
valores editables (la prima neta **inicial** = póliza − Σ anexos), las opciones (aseguradoras y
ramos activos más los actuales aunque estén inactivos, vendedores asignables más el actual) y los
bloqueos: la pantalla no depende de `polizas.crear` ni de los catálogos de Configuración, que
algunos perfiles con `polizas.editar` no tienen. Ambos exigen `polizas.editar` sobre esa póliza
(`exigir_edicion`, 403 auditado). La operación corre en una transacción con la fila bloqueada.

### D2 — Validaciones de la emisión

Se reutilizan `campos_faltantes` (obligatorios por tipo), los mensajes de referencias y
`poliza_con_numero` (409 `numero_duplicado` si otro registro tiene el número en la aseguradora
resultante, también al cambiar sólo la aseguradora). Las referencias se validan sólo si cambian: una
póliza con una aseguradora, un ramo o un vendedor hoy inactivos se puede corregir en otros campos.
El ramo nuevo (o el de siempre con aseguradora nueva) debe estar asociado a la aseguradora. El
vendedor nuevo debe estar en `vendedores.asignables(usuario)` (HU-017/HU-041). El modelo se valida
con `full_clean`, pero sólo se reportan los errores de los campos tocados (o de su grupo: fechas,
dinero): una póliza importada con datos incompletos (p. ej. sin prima) admite corregir su vendedor.
El tipo no se cambia (RN-2).

### D3 — Dinero: se edita la prima inicial y se suman los anexos

Si cambia algún insumo de la liquidación (prima neta, gastos, % IVA, % comisión —sólo con
`comisiones.ver`—, valor asegurado) o cambian la aseguradora o el ramo, el backend re-liquida la
prima **inicial** con `liquidacion.liquidar`:

- Misma aseguradora y ramo: con los porcentajes **congelados** de la póliza (IVA, comisión,
  retenciones), salvo los que el usuario ajuste; un cambio de prima no adopta la configuración de
  hoy del ramo.
- Aseguradora o ramo nuevos: con `liquidar_para` (la propuesta de la configuración actual) y los
  ajustes recibidos, como en la emisión.

Después se suma a cada monto `MONTOS_ANEXO` el Σ de los anexos (HU-054 D1: total = inicial
editada + anexos); los anexos conservan sus valores. Los totales que mande el cliente nunca se
usan. Se descartó re-liquidar el total sumando los anexos como prima: rompería `inicial + Σ anexos
= póliza`, del que depende la producción del tablero y la exportación.

### D4 — Cuotas

Si cambian el total a pagar, la vigencia o la periodicidad se llama a `cuotas.sincronizar`, que
conserva las cuotas con abonos y reparte lo pendiente en las fechas libres del plan nuevo; si lo
pagado supera el total nuevo, rebaja las parciales y deja el saldo a favor (HU-033 D5). La forma de
pago sigue a la periodicidad (`cuotas.forma_para`). Pagos, aplicaciones, recibos y giros nunca se
tocan.

### D5 — Vendedor, sede y cuenta dueña

Vendedor nuevo → `comisiones.congelar` (esquema del vendedor nuevo, su % del año de vigencia, sobre
la base guardada), `sede = vendedor.sede`, `asesor = cuenta_duena(vendedor, usuario)` como en la
emisión. Mismo vendedor y dinero cambiado → `comisiones.recalcular_congelada`: la misma base con los
porcentajes congelados en la póliza (HU-018 CA-5), no los del esquema de hoy.

Hoy no existe liquidación ni pago a vendedores (HU-037 pendiente): la consulta por periodo lee lo
congelado en la póliza, así que el vendedor nuevo la ve y el anterior deja de verla. No hay nada
«ya pagado al vendedor» que bloquear; cuando exista HU-037, cambiar el vendedor de una póliza con
detalle liquidado deberá responder 409 (pregunta abierta en la HU).

Tras aplicar los cambios se vuelve a exigir la edición sobre el resultado: nadie deja una póliza en
un estado que no podría editar.

### D6 — Bloqueos (409, nada cambia)

- `poliza_cancelada`: en una Cancelada sólo se corrigen datos; dinero, fechas, periodicidad,
  aseguradora y ramo no (la devolución registrada se calculó con ellos). Se reactiva primero.
- `poliza_renovada`: en una Renovada no cambian las fechas (la renovación empieza donde termina).
- `aseguradora_con_movimientos`: no se cambia la aseguradora si hay `DetalleGiro` de giros no
  anulados sobre aplicaciones de pagos de la póliza o `AplicacionComision` de pagos de comisiones no
  anulados sobre sus cuotas (dinero ya movido con la aseguradora anterior).
- `fechas_fuera_de_anexos` / `fechas_fuera_de_riesgos`: la vigencia nueva dejaría el inicio de un
  anexo o el ingreso o retiro de un riesgo (HU-050) por fuera.

`GET /edicion` devuelve estos bloqueos (texto por grupo) para deshabilitar los campos antes de
guardar; el PATCH los vuelve a verificar.

### D7 — Efectos secundarios

- Tomador nuevo en una póliza en vigor → pasa de Prospecto a Cliente (HU-009 RN-2), como en el
  alta.
- Vigencia nueva → se recalcula `fuera_de_vigencia` de los siniestros. Los avisos de vencimiento y
  el estado se calculan con `fecha_fin`, así que siguen solos.
- Documentos pendientes se calculan (HU-032 D6): un ramo o un tomador nuevos se reflejan solos.

### D8 — Historial

Un evento `editar` con `resumen = "Editó la póliza: <campos>"` y `datos.cambios = {campo: {antes,
despues}}`, que el historial (HU-030) ya muestra como «Edición». Las referencias se guardan con su
nombre (no el id), las fechas en ISO, el dinero como número. Los montos derivados que cambian
(IVA, prima anual, total a pagar) también se registran. Sin cambios reales no se escribe nada.

## Risks / Trade-offs

- [Cambiar la prima después de pagos deja saldo a favor] → `sincronizar` ya lo maneja y la
  cartera lo muestra; AMER decide si bloquea (pregunta abierta).
- [Cambiar el ramo/aseguradora toma los % de hoy] → igual que la emisión; los ajustes se pueden
  escribir a mano en la misma edición.
- [Los anexos conservan los % con que se liquidaron aunque cambien los de la póliza] → son
  registros; la suma sigue cuadrando.
- [Recibos de caja emitidos al tomador anterior] → se conservan como se emitieron (pregunta
  abierta).

## Migration Plan

Sin migraciones. Despliegue normal.

## Open Questions

Ver `docs/hu/HU-056-editar-poliza.md`.
