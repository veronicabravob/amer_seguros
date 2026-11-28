# HU-010 — Ver detalle de cliente

## Why

La ficha del cliente es la pantalla que se usa mientras se habla por teléfono. Hoy
`app/src/pages/clientes/ClienteDetailPage.tsx` muestra siempre un cliente del `mockData.ts`
(el primero si el id no existe), las pólizas se inventan con `genPolizasFor`, los interruptores de
notificación no se guardan y la actividad es decorativa. Este cambio sirve la ficha desde el API:
datos reales, pólizas del cliente (punto de extensión hasta E4/E5), preferencias persistidas y la
actividad leída de la bitácora.

## What Changes

- **Endpoints** `GET /api/clientes/{id}` (ficha con datos, preferencias y conteo de pólizas),
  `GET /api/clientes/{id}/polizas`, `GET /api/clientes/{id}/actividad` (últimos 10 eventos) y
  `PATCH /api/clientes/{id}/notificaciones`.
- **Punto de extensión** `services.polizas_del_cliente(cliente)`: hoy lista vacía; con E4/E5,
  las pólizas donde el cliente es tomador **o** asegurado (RN-1).
- **Actividad desde la bitácora** (`apps.core.models.Bitacora`): una sola fuente para cliente,
  póliza (HU-013) e historial (HU-030).
- **Pantalla** `ClienteDetailPage.tsx` conectada al API, sin `mockData`: encabezado, datos,
  bloque de pólizas con estado vacío y "Crear póliza", interruptores persistidos, actividad, y
  "Cliente no encontrado" para un id inexistente.

## Capabilities

### New Capabilities
<!-- Ninguna. -->

### Modified Capabilities
- `clientes`: ficha del cliente, pólizas del cliente, preferencias de notificación y actividad.

## Impact

**Código nuevo**
- `api/apps/clientes/tests/test_ficha.py`, `test_endpoints_ficha.py`.
- `app/src/pages/clientes/ClienteDetailPage.test.tsx`, `e2e/specs/hu-010-detalle-cliente.spec.ts`.

**Código modificado**
- `api/apps/clientes/{schemas,services,api}.py`.
- `app/src/api/clientes.ts`, `app/src/pages/clientes/ClienteDetailPage.tsx`.

**No se toca**
- `apps/core/*`, `apps/usuarios/*`.
