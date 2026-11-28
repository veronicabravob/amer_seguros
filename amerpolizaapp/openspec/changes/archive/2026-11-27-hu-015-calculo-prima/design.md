## Context

- HU-012 creó `Poliza` con la liquidación guardada (prima neta, gastos, % y valor de IVA, prima
  anual, total a pagar, % y valor de comisión, valor asegurado). La semilla la llenaba con un
  cálculo propio "como el del prototipo".
- HU-004 dejó en la aseguradora `pct_iva`, `pct_retencion`, `pct_retencion_iva` y
  `pct_retencion_ica`. HU-005 dejó en el ramo `calcular_iva_gastos` y, por aseguradora, el % de
  comisión y los gastos por defecto (`ComisionRamo`), con `comision_aplicable(ramo, aseguradora)`.
- HU-013 muestra la liquidación guardada y oculta la comisión sin `comisiones.ver`.

## Goals / Non-Goals

**Goals**
- Un solo cálculo, en el backend, con `Decimal` y reglas de redondeo explícitas.
- Previsualizar sin guardar (`POST /api/polizas/liquidar`) para el paso 3 de HU-014.
- Congelar con la póliza todo lo que interviene (porcentajes y valores).

**Non-Goals**
- Reparto de la comisión con el vendedor y su base "prima neta / agencia" (HU-017, HU-018).
- Financiación, cuotas, anexos que cambian valores (HU-027 generará una liquidación nueva).

## Decisions

### D1 — Fórmula (RN-1, RN-2)

`r(x)` = redondeo al peso con `ROUND_HALF_UP` (0,5 sube). Cada valor que se muestra se redondea
**una sola vez** desde su valor exacto; los complementos se obtienen por diferencia de valores ya
redondeados para que las sumas cuadren al peso.

```
p        = pct_iva / 100            (0 si el ramo no aplica IVA)
modo "neta":   prima_neta  = r(prima)
               iva_prima   = r(prima_neta × p)
               prima_total = prima_neta + iva_prima
modo "total":  prima_total = r(prima)
               prima_neta  = r(prima_total / (1 + p))
               iva_prima   = prima_total − prima_neta
gastos       = r(gastos_expedicion)
iva_gastos   = r(gastos × p)        si el ramo tiene "calcular IVA a gastos", si no 0
valor_iva    = iva_prima + iva_gastos
total_pagar  = prima_neta + gastos + valor_iva
c            = prima_neta × pct_comision / 100              (exacto, sin redondear)
valor_comision      = r(c)
valor_retencion     = r(c × pct_retencion / 100)
valor_retencion_iva = r(c × pct_iva_comision / 100 × pct_retencion_iva / 100)
                      si AGENCIA_RESPONSABLE_IVA, si no 0  (D7, decisión del 2026-11-27)
valor_retencion_ica = r(c × pct_retencion_ica / 100)
comision_neta = máx(0, valor_comision − valor_retencion − valor_retencion_iva − valor_retencion_ica)
```

Invariantes probadas: `prima_neta + iva_prima = prima_total`, `total_pagar = prima_neta + gastos +
valor_iva`, `comision_neta + retenciones = valor_comision` (salvo el tope en 0).

### D2 — Modo de captura (CA-1 de HU-015 frente a CA-6 de HU-014)

HU-015 CA-1 parte de la prima total con IVA incluido; HU-014 CA-6 captura la prima neta. El
servicio acepta ambos (`modo = "neta" | "total"`, por defecto `"neta"`). El asistente captura la
prima neta; la semilla (primas del prototipo con IVA incluido) usa `"total"`.

### D3 — Ramo sin IVA (CA-2)

Nuevo `Ramo.aplica_iva` (por defecto `true`). Si es `false`, `pct_iva = 0` aunque se envíe otro:
IVA cero y prima neta igual al total. La semilla lo apaga en los ramos de Vida.

### D4 — Base de la comisión (CA-3; decisión abierta 1 del brief)

La comisión que se liquida aquí es la de la **agencia** (la que paga la aseguradora) y su base es
siempre la **prima neta** (sin gastos ni IVA). La base "agencia" del texto de la HU es la del
vendedor (HU-017 CA-4) y se resuelve en HU-018. La respuesta expone `base_comision = "prima_neta"`.

### D5 — Gastos de expedición (decisión abierta 3)

Se proponen desde `ComisionRamo.gastos_defecto` (ramo × aseguradora) y se pueden ajustar por
póliza. La fórmula del prototipo (máx(5 000; prima × 0,3 %)) se descarta.

### D6 — Valor asegurado (decisión abierta 2)

Es un dato de entrada (≥ 0), no un cálculo. El "prima × 40" del prototipo se descarta.

### D7 — Retenciones (CA-5; decisión abierta 4)

Los tres porcentajes de la aseguradora se aplican, cada uno por separado, sobre la comisión bruta
exacta (sin cascada) y se descuentan de la comisión: es la lectura literal de la HU. Si la suma de
porcentajes supera 100 se rechaza (`422`, campo `pct_retencion`).

**Decisión del producto (2026-11-27, `fix/HU-015-reteiva`)** — reemplaza la lectura literal:

- La retención en la fuente y la ReteICA siguen sobre la comisión bruta exacta.
- La **ReteIVA** se calcula sobre el **IVA de la comisión**: `r(c × %IVA × %ReteIVA)`. El %IVA es el
  configurado en la aseguradora (`Aseguradora.pct_iva`), no un 19 fijo, y no depende de que el
  ramo esté exento (la comisión es un servicio de la agencia). Con 19 % y 15 %: `r(c · 0,19 · 0,15)`.
- Sólo aplica si la agencia es **responsable de IVA**: `settings.AGENCIA_RESPONSABLE_IVA`
  (variable `AMER_AGENCIA_RESPONSABLE_IVA`, por defecto `1`; `0` la apaga). Si no lo es, la
  ReteIVA es 0 y el `% ReteIVA` congelado en la póliza queda en 0.
- La validación de "más de 100" usa el porcentaje efectivo (`%ReteIVA × %IVA / 100`).
- Redondeo y tope sin cambios: `ROUND_HALF_UP` al peso desde el valor exacto y
  `comision_neta = máx(0, r(c) − Σ retenciones)`.
- Es una sola línea aislada en `liquidacion.liquidar` (`retencion_iva = …`), con
  `Entrada.tasa_iva_comision`.

### D8 — Propuesta y ajustes (HU-014 RN-4)

`proponer(ramo, aseguradora)` → `pct_iva` de la aseguradora (o 0), `pct_comision` de
`comision_aplicable` (o 0 si el ramo no está asociado a la aseguradora) y `gastos_defecto`.
Ajustes: `pct_iva` sólo si el ramo aplica IVA; `gastos_expedicion` siempre; `pct_comision` sólo
quien tiene `comisiones.ver` (a los demás se les ignora y se usa la propuesta). Los porcentajes
llegan con hasta dos decimales entre 0 y 100.

### D9 — Endpoint (RN-1)

`POST /api/polizas/liquidar` con `polizas.crear` (quien puede emitir). Entrada: `ramo_id`,
`aseguradora_id`, `prima`, `modo`, y opcionales `gastos_expedicion`, `pct_iva`, `pct_comision`,
`valor_asegurado`. Salida: todos los valores de D1 + `aplica_iva`, `calcular_iva_gastos`,
`base_comision`. Comisión, retenciones y comisión neta llegan `null` sin `comisiones.ver`
(HU-020 RN-2). Prima ≤ 0 → `422` campo `prima` "La prima debe ser mayor que cero" (CA-7). Ramo o
aseguradora inexistente → `422` en su campo.

### D10 — Congelado (RN-3)

La póliza guarda además `pct_retencion`, `pct_retencion_iva`, `pct_retencion_ica`,
`valor_retencion`, `valor_retencion_iva`, `valor_retencion_ica` y `comision_neta` (migración
`polizas/0002`, valores por defecto 0). El detalle lee siempre lo guardado; cambiar después el
ramo o la aseguradora no altera la póliza. `iva_prima` (= prima anual − prima neta) e
`iva_gastos` (= IVA − IVA de la prima) se derivan al leer.

### D11 — Presentación (CA-6)

Todo valor monetario se muestra con `fmt()` (`$ 14.880.000`): sin decimales, separador de miles
con punto. `pesos(texto)` envuelve el `Decimal` que llega como texto. La tarjeta del detalle agrega
"Retenciones" y "Comisión neta" sólo si llegan (perfiles con `comisiones.ver`).

## Risks / Trade-offs

- ~~[Retención de IVA sobre la comisión]~~ Resuelto el 2026-11-27: ReteIVA sobre el IVA de la
  comisión y sólo si la agencia es responsable de IVA (D7).
- [Pólizas anteriores a la migración] quedan con retenciones en 0 y la migración copia la
  comisión bruta en la comisión neta; no hay datos productivos aún.
