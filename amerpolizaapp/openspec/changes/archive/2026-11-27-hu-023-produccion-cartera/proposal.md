# HU-023 — Producción mensual y cartera por ramo

## Why

Los indicadores dicen cómo va hoy la cartera; la producción mensual y la composición por ramo dicen
hacia dónde va. Hoy ambos bloques del tablero se dibujan con `productionRaw` y `ramosCartera` sobre
los datos fijos del prototipo. Este cambio los calcula en el backend con reglas fijas de
agregación.

## What Changes

- `services.produccion(usuario, meses)` y `services.cartera_por_ramo(usuario)` en `apps.tablero`.
- Endpoints `GET /api/dashboard/produccion?meses=6` y `GET /api/dashboard/cartera-ramo`.
- El gráfico de producción y la lista de cartera por ramo de `DashboardPage.tsx` leen el API, con
  meses en cero, barra proporcional y texto accesible por barra.
- La comisión por ramo sólo sale del backend con `comisiones.ver`.

## Capabilities

### New Capabilities
<!-- Ninguna. -->

### Modified Capabilities
- `tablero-indicadores`: se agregan la serie de producción y el agregado por ramo.

## Impact

- `api/apps/tablero/` (`services`, `schemas`, `api`, `tests/test_produccion_cartera.py`).
- `app/src/api/tablero.ts`, `app/src/pages/DashboardPage.tsx` y su prueba.
- `e2e/specs/hu-023-produccion-cartera.spec.ts`.
- No se tocan la emisión, la liquidación ni los vendedores (E6).
