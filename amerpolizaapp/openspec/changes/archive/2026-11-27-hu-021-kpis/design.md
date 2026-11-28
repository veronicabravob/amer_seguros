## Context

- E4 dejó la póliza con su ciclo de vida guardado (`estado`: Vigente, Cancelada, Renovada) y la
  vigencia calculada por fechas en `apps/polizas/vigencia.py` (Por vencer = vence entre hoy y
  30 días, HU-012 RN-1). E5 congeló la liquidación en cada póliza (HU-015 RN-3).
- `apps.polizas.services.polizas_visibles(usuario)` decide qué pólizas ve cada usuario. Por
  decisión del producto todos los usuarios verán todas las sedes; ese ajuste llega en otro cambio
  y el tablero no filtra sedes por su cuenta.
- La matriz de HU-020 (`apps/usuarios/permisos.py`) define "sus pólizas" como aquellas donde el
  usuario es el asesor asignado (design D2 de `hu-020-roles-permisos`).

## Goals / Non-Goals

**Goals**
- Indicadores calculados en el backend, en una sola consulta, verificables con fechas fijas.
- Una sola regla de "por vencer" en el sistema.
- Comparativo mensual que no invente historia.

**Non-Goals**
- Cortes mensuales guardados (tabla de instantáneas): no se crean; el corte se reconstruye.
- Filtros de fecha o de sede sobre el tablero; exportación.
- Caché: con una sola consulta agregada no hace falta (decisión abierta 4 del brief).

## Decisions

### D1 — Alcance: `polizas_visibles` + cartera propia (decisión abierta 3)

`tablero.services.cartera(usuario)` parte de `polizas_visibles(usuario)` y, si la matriz da a
`dashboard.ver` alcance `propias`, filtra `asesor = usuario`. Se cambia la matriz:
`dashboard.ver = {Administrador: todas, Asesor: propias, Cobros: todas, Recepción: todas}`. El
menú no cambia (sigue derivándose de tener `dashboard.ver`). Cobros y Recepción ven la agencia:
la HU sólo pide recortar al asesor.

### D2 — Comparativo contra el cierre del mes anterior (decisión abierta 2)

El corte es el **último día del mes anterior** (`cierre_mes_anterior(hoy)`). No hay instantáneas:
el valor del corte se reconstruye por fechas con la regla "figuraba como Vigente en el corte":

- `fecha_expedicion <= corte` (ya existía),
- no está Cancelada (la fecha de cancelación no se guarda: se excluye también del pasado),
- si está Renovada, cuenta mientras su renovación (`poliza_origen`) no se había expedido en el
  corte; así la póliza y su renovación no cuentan dos veces.

Hoy, en cambio, manda el `estado` guardado (`estado = Vigente`), igual que los chips del listado.
`variacion = (actual − anterior) / anterior × 100`, redondeada a un decimal (mitad hacia arriba).
Si `anterior = 0` la variación es `null` (CA-3): sin base no hay porcentaje, y nunca se muestra
"0 %".

### D3 — Definición de cada indicador (RN-1, RN-2; decisión abierta 1)

Evaluados en el día `d` (hoy o el corte), sobre la cartera de D1:

| Indicador | Regla |
|---|---|
| Pólizas activas | Vigentes en `d` con `fecha_fin >= d` (Vigentes + Por vencer del listado) |
| Prima anual en cartera | Suma de `prima_total` (prima anual con IVA, guardada) de las activas |
| Por vencer (30 días) | Vigentes en `d` con `d <= fecha_fin <= d + 30` (HU-012 RN-1) |
| Renovaciones abiertas | Vigentes en `d`, `renovable = true` y `d − 30 <= fecha_fin <= d + 30` |

"Renovaciones abiertas" = pólizas renovables que vencen en los próximos 30 días o vencieron hace
30 días o menos y siguen sin renovar (`estado = Vigente`). `vencidas` cuenta las de ese grupo con
`fecha_fin < hoy` (el texto "N vencidas" del prototipo). Una póliza renovada (`estado = Renovada`,
HU-016) sale del indicador al instante. La ventana de 30 días después del vencimiento es la
constante `DIAS_RENOVACION_VENCIDA`.

### D4 — Una sola consulta (RN-3)

`kpis()` hace un único `aggregate` con `Count(filter=…)` y `Sum(filter=…)` condicionales; la
reconstrucción de las Renovadas va como `Exists` dentro de la misma sentencia. Las sumas se
devuelven con dos decimales.

### D5 — Contrato `GET /api/dashboard/kpis`

```json
{
  "fecha_corte": "2026-11-27", "fecha_comparacion": "2026-10-31", "alcance": "agencia",
  "polizas_activas": {"valor": 10, "anterior": 9, "variacion": 11.1},
  "prima_cartera": {"valor": "171930000.00", "anterior": "165000000.00", "variacion": 4.2},
  "por_vencer": {"valor": 3, "anterior": 2, "variacion": 50.0},
  "renovaciones_abiertas": {"valor": 4, "anterior": 3, "variacion": 33.3, "vencidas": 1}
}
```

Permiso `dashboard.ver` (todos los perfiles); 401 sin sesión. No incluye comisiones.

### D6 — Pantalla

`DashboardPage.tsx` conserva las clases del prototipo (`.kpis`, `.kpi`, `.kpi-num`, `.kpi-dl`).
Cada tarjeta lleva `data-testid="kpi-<clave>"`, su valor `kpi-<clave>-valor` y su variación
`kpi-<clave>-variacion`. Variación: `▲ 4,2% vs mes anterior` en `.up` si es positiva, `▼` en
`.dn` si es negativa, `= 0% vs mes anterior` neutro si es cero. Sin variación, "Por vencer"
conserva "Requieren gestión" y "Renovaciones abiertas" muestra "N vencidas" (textos del
prototipo); las otras dos no muestran línea. La prima se abrevia en millones con un decimal como
máximo (`millones()`: `$4.812M`, `$171,9M`) y el valor exacto con `fmt()` va en el `title`.
Mientras carga se muestra "…" y si falla, un aviso con "Reintentar".

## Risks / Trade-offs

- **Historia reconstruida**: una cancelación no tiene fecha, así que una póliza cancelada este mes
  desaparece también del corte anterior. Se resuelve guardando la fecha de cancelación (épica de
  cancelaciones) y ajustando `_vigentes_al`.
- **Pólizas cargadas con fechas pasadas** cuentan en el corte anterior aunque se hayan registrado
  hoy: se usa la fecha de expedición, no la de creación del registro.
