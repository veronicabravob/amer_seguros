## Context

Ver proposal.md. Con HU-027 `anexos.registrar` liquida otra vez **toda** la póliza con la «nueva
prima neta» (reemplazo), guarda `liquidacion_anterior/nueva` en el anexo y llama a
`cuotas.sincronizar`, que reparte el nuevo `total_pagar` en las cuotas sin abonos. Leen los campos
de la liquidación de la póliza: cuotas y cartera (HU-033), comisiones por cobrar y su causación
proporcional a lo pagado (HU-036, `causacion.py`), por pagar a aseguradoras (HU-035), cancelación a
prorrata (HU-045), renovación (propone la prima), tablero (HU-038) y exportación (HU-042).

## Goals / Non-Goals

**Goals:** el anexo como movimiento con su propia prima, fechas y signo; producción por mes de
expedición del anexo; migrar los anexos existentes sin mover un peso de las pólizas.

**Non-Goals:** cambiar la comisión del vendedor (HU-018) por el anexo; gastos de expedición en el
anexo; cargar los valores de los anexos importados del sistema anterior; editar o anular anexos.

## Decisions

### D1 — La póliza guarda el total vigente; la prima inicial se deriva

Dos opciones:

1. **Póliza = total (inicial + anexos)** y el anexo guarda sus propios valores; la prima inicial es
   `póliza − Σ anexos`.
2. Póliza = inicial y el total se calcula sumando los anexos donde haga falta.

Se elige **1**. Todo lo que hoy cobra, causa o devuelve (cuotas, cartera, Por cobrar, comisiones
por cobrar, por pagar, cancelación, renovación, avisos) sigue leyendo los mismos campos y ve el
total correcto sin tocar una línea; sólo la **producción** (tablero y exportación) necesita
separar lo inicial de los anexos, y lo hace con una resta en SQL. Con la opción 2 habría que
cambiar cada lector de cobro y comisiones (el riesgo más caro: dinero cobrado). Tampoco se guardan
columnas «inicial» en la póliza: la emisión, la renovación, la importación y la semilla tendrían
que mantenerlas, y la resta no necesita mantenimiento.

### D2 — Valores del anexo

`Anexo` gana `fecha_expedicion`, `fecha` pasa a `fecha_inicio` (rename) y guarda con signo
`prima_neta`, `valor_iva`, `prima_total`, `total_pagar`, `valor_comision`, `valor_retencion`,
`valor_retencion_iva`, `valor_retencion_ica` y `comision_neta` (columnas, para sumarlas en SQL).
`prima_neta` sigue admitiendo `null` = anexo sin movimiento de prima. El anexo se liquida con
`liquidacion.liquidar` sobre el valor absoluto, modo neta, los porcentajes congelados de la póliza
y **sin gastos**; en una devolución se niegan todos los montos (el redondeo es simétrico). La
póliza suma cada monto del anexo a su campo (no se re-liquida el total): así `inicial + Σ anexos`
cuadra al peso con la póliza. `liquidacion_anterior/nueva` siguen siendo la liquidación de la
póliza antes y después (actividad y tabla). El valor asegurado sigue siendo reemplazo (RN-3).

### D3 — Entrada del API y validaciones

`tipo_movimiento` (`cobro` | `devolucion`) + `prima_neta` positiva (la dirección la da el tipo; un
negativo se rechaza para no tener dos signos). Fechas obligatorias, `fecha` se acepta como
sinónimo de `fecha_inicio` para no romper a quien ya llama al servicio. Una devolución no puede
dejar `prima_neta` de la póliza ≤ 0 (la póliza exige prima positiva).

### D4 — Cobro del anexo

Se mantiene el mecanismo de HU-033 D5: el nuevo total se reparte en las cuotas sin abonos. Se
corrige el caso en que todas las fechas del plan ya tienen cuotas con abonos (póliza pagada): la
cuota nueva vencía en la última fecha del plan (para una póliza de contado, 30 días después del
inicio de la póliza: vencida desde el primer día). Ahora vence 30 días después del inicio del
último anexo con prima, si es posterior. Se deriva de los datos, así que una regeneración posterior
(cambio de periodicidad, reverso de un pago) deja la misma fecha. No se crean «cuotas del anexo»
aparte: `sincronizar` borra y regenera las cuotas sin abonos, y marcar cuotas por anexo obligaría a
cambiar su algoritmo, la importación de la cartera y los reversos.

### D5 — Producción (tablero y exportación)

Tablero: `primas del mes = Σ póliza.prima_total (pólizas del mes) − Σ anexo.prima_total (anexos de
esas pólizas) + Σ anexo.prima_total (anexos expedidos en el mes)`; igual con `valor_comision`. Una
consulta agregada sobre `Anexo` por bloque (la serie: dos agrupadas por mes), sin recorrer pólizas
(HU-038 D9). Canceladas excluidas como hoy.

Exportación de pólizas: la fila de la póliza con cifras iniciales (las mismas restas) y una fila por
anexo. Con rango, el anexo se filtra por **su** fecha (la que se eligió en «Exportar por»: su
expedición o su inicio) sobre las pólizas del filtro sin el rango; sin rango o con selección, todos
los anexos de las pólizas exportadas. Las filas se ordenan por la fecha elegida (desc.) y la
póliza antes que sus anexos. El límite síncrono cuenta pólizas + anexos.

### D6 — Cancelación

`devolucion()` prorratea la parte inicial sobre la vigencia de la póliza y cada anexo con prima
sobre `[su inicio, fin]` con los días no causados a la fecha de cancelación; suma y no baja de 0.

### D7 — Migración

`0019` (esquema): rename, `fecha_expedicion` nula en la base (obligatoria en el servicio y la
importación), montos con `default=0`. `0020` (datos, `RunPython` reversible): para cada anexo con
`liquidacion_nueva`, la diferencia nueva − anterior de cada monto (prima en `null` si la diferencia
es cero); `fecha_expedicion = fecha_inicio`. No toca las pólizas. La reversa reconstruye la «nueva
prima neta» de `liquidacion_nueva` y pone los montos en cero. Una prueba con datos sintéticos
verifica `inicial + Σ anexos = póliza` y que las pólizas no cambian.

## Risks / Trade-offs

- [Una re-importación de pólizas pisa los valores de la póliza con los del origen (prima inicial)
  y deja los anexos sumados fuera] → ya ocurría con el reemplazo; se documenta y la importación no
  toca anexos registrados en la aplicación.
- [La comisión de la agencia del anexo se causa con lo pagado de toda la póliza, no por anexo] →
  la causación es proporcional al total y el total incluye el anexo: la suma cuadra.
- [Los anexos migrados eran reemplazos sobre toda la vigencia; su prorrata ahora es desde su
  fecha] → la devolución es sugerida y editable.
- [Romper a quien llame al API con `prima_neta` = nueva prima] → sólo lo usa la aplicación; se
  actualizan el frontend y las pruebas en el mismo cambio.

## Migration Plan

`migrate` aplica 0019 y 0020. Reversa: `migrate polizas 0018` (0020 reconstruye los valores de
reemplazo; 0019 deshace el esquema).

## Open Questions

Ver `docs/hu/HU-054-anexo-prima-adicional.md`: devoluciones, comisión del anexo (aseguradora y
vendedor), gastos en anexos, valores de los anexos importados.
