# HU-021 — Indicadores del tablero

## Why

El tablero es la primera pantalla que se ve al entrar y hoy muestra cuatro números escritos en
`app/src/pages/DashboardPage.tsx` (685 pólizas, $4.812M, 23 y 11). Un gerente no puede decidir con
ellos. Este cambio calcula los cuatro indicadores en el backend sobre las pólizas reales, los
compara con el cierre del mes anterior y recorta la cartera del asesor, conservando el diseño del
prototipo.

## What Changes

- **App nueva `apps.tablero`** (sin modelos) con `services.kpis(usuario)` y el endpoint
  `GET /api/dashboard/kpis`.
- **Cuatro indicadores** en una sola consulta agregada: pólizas activas, prima anual en cartera
  (de la liquidación guardada), por vencer (30 días) y renovaciones abiertas (con cuántas ya
  vencieron).
- **Comparativo** contra el último día del mes anterior, reconstruido por fechas; la variación se
  omite cuando no hay valor en ese corte.
- **Alcance por rol** desde la matriz de HU-020: `dashboard.ver` pasa a alcance `propias` para el
  Asesor comercial (sus pólizas como asesor asignado); los demás perfiles ven todas las pólizas
  visibles (`polizas_visibles`).
- **Pantalla**: las cuatro tarjetas de `DashboardPage.tsx` leen el API, con la variación con
  signo y color, el valor monetario abreviado en millones y el exacto en el `title`.

## Capabilities

### New Capabilities
- `tablero-indicadores`: indicadores del tablero con comparativo mensual y alcance por rol.

### Modified Capabilities
<!-- Ninguna en las specs: la spec de control de acceso no fija el alcance de dashboard.ver. -->

## Impact

**Código nuevo**
- `api/apps/tablero/` (`services`, `schemas`, `api`, `tests/`).
- `app/src/api/tablero.ts`, `app/src/pages/DashboardPage.test.tsx`.
- `e2e/specs/hu-021-kpis.spec.ts`, `e2e/apoyo/tablero.ts`.

**Código modificado**
- `api/config/api.py`, `api/config/settings/base.py`.
- `api/apps/usuarios/permisos.py`: `dashboard.ver` del Asesor con alcance `propias`.
- `app/src/pages/DashboardPage.tsx`, `app/src/data/helpers.ts` (formato en millones).

**No se toca**
- La bandeja "Requiere tu atención" (HU-022), la producción y la cartera por ramo (HU-023), que
  siguen con datos del prototipo hasta sus cambios.
- `polizas_visibles` y la regla de sedes (otro cambio la ajusta); la emisión, la liquidación y
  los vendedores (E6).
