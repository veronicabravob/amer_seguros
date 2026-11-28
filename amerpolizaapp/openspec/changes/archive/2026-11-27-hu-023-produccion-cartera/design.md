## Context

- `apps.tablero` (HU-021, HU-022) ya calcula indicadores y bandeja sobre `cartera(usuario)`.
- El prototipo dibuja "Producción mensual" con `productionRaw` y "Cartera por ramo" con
  `ramosCartera(policies)` de `helpers.ts`, ambos sobre `mockData.ts`. El gráfico es CSS
  (`.prodchart`, `.prodcol`, `.prodbar`, `.prodcol.on`) y la barra de ramo es `.bar > i`.

## Goals / Non-Goals

**Goals**
- Serie mensual y agregado por ramo en el backend, cada uno en una consulta.
- Reglas fijas para que los números sean comparables mes a mes.

**Non-Goals**
- Comparativos por asesor, aseguradora o sede; rango de fechas configurable; exportación.
- Librerías de gráficos.

## Decisions

### D1 — Qué es "producción" (decisiones abiertas 1 y 3)

Una póliza cuenta en el mes de su `fecha_expedicion` (RN-1), sea cual sea su estado actual (una
cancelada después igual se produjo ese mes). La unidad del gráfico es el **número de pólizas
nuevas** (`es_renovacion = false`), como dice su título ("pólizas nuevas este mes"). La serie
devuelve además `renovaciones` y `prima` (prima anual de las nuevas) por mes, para que el producto
pueda cambiar la unidad sin tocar el backend.

### D2 — Serie de seis meses (CA-1, CA-4)

`meses` (por defecto 6, entre 1 y 24) incluye el actual. Se agrupa con `TruncMonth` en una consulta
y se rellenan en cero los meses sin pólizas. Cada mes: `mes` (`AAAA-MM`), `etiqueta` (`Ene`…`Dic`),
`nuevas`, `renovaciones`, `prima`, `actual`. Arriba del gráfico: `mes_actual` y `variacion` frente
al mes anterior (misma regla que HU-021: `null` si el mes anterior fue cero).

### D3 — Cartera por ramo (CA-2, CA-3, RN-2)

Pólizas con `estado = Vigente` y `fecha_fin >= hoy` (las "activas" de HU-021), agrupadas por ramo
principal: `polizas`, `prima` (suma de `prima_total` guardada) y `comision` (suma de
`valor_comision` guardado, `null` sin `comisiones.ver`). Orden: prima descendente, empates por
nombre. `porcentaje` = prima / prima del primero × 100, redondeado (el primero, 100).

### D4 — Alcance (decisión abierta 2)

Los dos bloques usan `cartera(usuario)`, como los indicadores: el asesor ve su cartera.

### D5 — Contratos

`GET /api/dashboard/produccion?meses=6`:

```json
{"mes_actual": 4, "variacion": 33.3,
 "serie": [{"mes": "2026-06", "etiqueta": "Jun", "nuevas": 0, "renovaciones": 0,
            "prima": "0.00", "actual": false}, "…"]}
```

`GET /api/dashboard/cartera-ramo`:

```json
[{"ramo": "Cumplimiento", "polizas": 4, "prima": "77100000.00", "comision": "11565000.00",
  "porcentaje": 100}, "…"]
```

Ambos con `dashboard.ver`; 401 sin sesión; `meses` fuera de rango → 422.

### D6 — Pantalla

Se conserva el marcado del prototipo. Cada columna: `data-testid="prod-mes-AAAA-MM"`,
`role="img"` y `aria-label="Jun 2026: 4 pólizas nuevas"` (CA-5); la altura es
`nuevas / máximo × 100 %` (0 % si el máximo es 0); la columna actual lleva `.on`. Cada ramo:
`data-testid="ramo-fila"`, con nombre, "N pólizas · $ X" (`fmt()`), "· comisión $ Y" cuando llega,
y la barra con `width: porcentaje %`. Sin pólizas vigentes: "Sin pólizas vigentes".
`productionChart`, `ramosCartera`, `productionRaw` dejan de usarse en el tablero.
