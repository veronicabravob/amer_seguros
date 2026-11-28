## Context

- HU-015 congela en la póliza la comisión **de la agencia** (ramo × aseguradora), sus retenciones
  (ReteIVA sobre el IVA de la comisión desde `fix/HU-015-reteiva`) y la comisión neta.
- HU-017 dejó el vendedor con su esquema (`base_comision`, `pct_comision`, `pct_iva`,
  `pct_retencion`, `pct_retencion_ica`, `es_agencia`, porcentajes por año con `pct_para_anio`) y
  `Poliza.vendedor`.
- HU-020 RN-2: sólo quien tiene `comisiones.ver` (Administrador) ve valores de comisión.

## Goals / Non-Goals

**Goals:** comisión del vendedor por póliza, congelada al emitir; detalle por póliza; consulta por
vendedor y periodo con total.

**Non-Goals:** pagos, cuentas de cobro, conciliación, exportación (HU-025), comisiones de anexos
(HU-027).

## Decisions

### D1 — Se congela al emitir (CA-5)

La póliza guarda la comisión del vendedor junto con el resto de la liquidación (HU-015 RN-3):
`vendedor_base`, `vendedor_anio`, `vendedor_valor_base`, `vendedor_pct_comision`,
`vendedor_valor_comision`, `vendedor_pct_retencion`, `vendedor_valor_retencion`,
`vendedor_pct_retencion_ica`, `vendedor_valor_retencion_ica`, `vendedor_pct_iva`,
`vendedor_valor_iva`, `vendedor_neto` y `vendedor_total_pagar` (migración `0005`).
`comisiones.services.congelar(poliza)` los calcula en `emision.crear_poliza` (y en la semilla).
Cambiar después el esquema del vendedor no toca las pólizas emitidas; el reporte lee lo guardado,
no recalcula. Las pólizas anteriores a la migración quedan en 0.

### D2 — Cálculo (RN-1)

Función pura `apps.comisiones.calculo.liquidar_vendedor`. Con `b` la base y `c = b × % / 100`
exacta:

```
b = prima_neta                       si la base es "Prima neta"
    valor_comision (agencia, bruta)   si es "Comisión agencia sin deducciones"
    comision_neta (agencia, neta)     si es "Comisión agencia con deducciones"
%             = pct_para_anio(vendedor, año de vigencia)   (HU-017 D5)
bruta         = r(c)
retención     = r(c × %retención / 100)
ReteICA       = r(c × %ICA / 100)
neto          = máx(0, bruta − retención − ReteICA)
IVA           = r(c × %IVA / 100)  sólo si el vendedor es agencia (persona jurídica que factura)
total a pagar = neto + IVA
```

`r` = `al_peso` de HU-015 (`ROUND_HALF_UP` al peso). Las retenciones del vendedor se aplican sobre
la comisión bruta exacta, igual que las de la agencia.

### D3 — Año de vigencia

`año = 1` en una emisión nueva; una renovación (HU-016) es el año de su origen + 1
(`polizas.services.anio_de_vigencia`, que recorre `poliza_origen`).

### D4 — Póliza sin vendedor (CA-3)

Todo en 0 y `sin_vendedor = true`: la pantalla dice "Sin vendedor asignado · comisión de vendedor
$ 0".

### D5 — Comisión del vendedor frente a la de la agencia (decisión abierta 2)

Se permite que la del vendedor supere a la de la agencia (p. ej. base Prima neta con un % mayor que
el del ramo), pero se marca `excede_agencia = true` y la pantalla lo avisa. No se bloquea la
emisión.

### D6 — API (sólo `comisiones.ver`)

| Método | Ruta | Respuesta |
|---|---|---|
| GET | `/api/polizas/{id}/comision` | comisión de la agencia y del vendedor de la póliza |
| GET | `/api/comisiones?vendedor=&desde=&hasta=` | pólizas del vendedor en el periodo y totales |

El periodo usa `fecha_expedicion` (RN-2), con ambos extremos incluidos; `desde > hasta` → 422.
Entran todas las pólizas del vendedor emitidas en el periodo, renovaciones incluidas (cada
renovación es una póliza con su propia comisión, decisión abierta 4); las canceladas también
aparecen, con su estado, porque no hay regla de reverso todavía.

### D7 — Pantallas (decisión abierta 1)

- Detalle de la póliza: tarjeta lateral "Comisión del vendedor" en la pestaña Resumen, sólo con
  `comisiones.ver`.
- Consulta por periodo: pantalla nueva `/configuracion/comisiones` ("Comisiones por vendedor"),
  enlazada desde el panel de Configuración (sólo Administrador), con `.toolbar` (vendedor, desde,
  hasta), `.tblwrap`/`.tbl`, fila de totales y `.empty`.

## Reutilización visual

`.side-card`, `.kv`, `.money`, `.sc-hd`, `.toolbar`, `.selctl`, `.sel`, `.inp`, `.tblwrap`, `.tbl`,
`.empty`, `.hint`, `.pagehd`, `.det-back`. Sin componentes nuevos.

## Risks / Trade-offs

- [IVA del vendedor] Sólo se suma cuando el vendedor es agencia; un vendedor natural responsable de
  IVA no está contemplado (el esquema no tiene esa marca). Decisión para el producto.
- [Canceladas en el periodo] Sin regla de reverso, aparecen con su comisión.
