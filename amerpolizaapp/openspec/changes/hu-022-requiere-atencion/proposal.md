# HU-022 — Bandeja "Requiere tu atención"

## Why

Un asesor no puede revisar toda la cartera cada mañana. El bloque "Requiere tu atención" del
tablero muestra hoy cinco filas fijas de `mockData.ts` cuyos botones no hacen nada. Este cambio lo
convierte en una lista de trabajo real: pólizas vencidas y por vencer de la cartera del usuario,
en orden de urgencia, con una acción por fila y un "Ver todo" que abre el listado filtrado.

## What Changes

- `services.atencion(usuario)` en `apps.tablero` y el endpoint `GET /api/dashboard/atencion`:
  máximo 10 elementos ordenados por urgencia, total y conteo por tipo, y el chip de "Ver todo".
- Tipos `vencida` y `por_vencer` con las reglas de los chips del listado; `renovacion` (HU-016) y
  `cobro` (HU-029) quedan en el contrato como puntos de extensión que hoy devuelven vacío.
- Acción por fila: "Renovar" si la póliza es renovable y el usuario puede editarla; si no,
  "Gestionar" (vencida) o "Contactar" (por vencer).
- La pantalla conecta el bloque del prototipo al API, con semáforo, estado vacío y error.

## Capabilities

### New Capabilities
- `bandeja-atencion`: bandeja priorizada de pendientes del tablero.

### Modified Capabilities
<!-- Ninguna. -->

## Impact

**Código nuevo / modificado**
- `api/apps/tablero/` (`services`, `schemas`, `api`, `tests/test_atencion.py`).
- `app/src/api/tablero.ts`, `app/src/pages/DashboardPage.tsx` y su prueba.
- `e2e/specs/hu-022-requiere-atencion.spec.ts`, `e2e/apoyo/tablero.ts`.

**No se toca**
- El asistente de renovación (HU-016, E6): "Renovar" abre la póliza hasta que exista.
- Recordatorios (HU-026) y bitácora de cobro (HU-029).
- `attentionItems` sigue en `mockData.ts` para otras pantallas del prototipo que lo usen.
