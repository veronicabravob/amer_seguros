# HU-029 — Bitácora de cobro

## Why

El perfil de Cobros existe pero no tiene dónde trabajar: nadie sabe qué se le dijo al cliente ni
cuándo volver a llamarlo, y la bandeja del tablero no puede mostrar cobros pendientes.

## What Changes

- **Modelos** `GestionCobro` y `PagoCobro`, inmutables (no se editan ni se borran).
- **Estado de cobro y saldo derivados**: Pagada, Pago comprometido, En mora o Pendiente; saldo =
  total a pagar − pagos.
- **Endpoints** `GET/POST /api/polizas/{id}/cobros` y `POST /api/polizas/{id}/pagos`.
- **Matriz (HU-020)**: el Asesor comercial recibe `cobros.ver` (lectura); registrar sigue siendo de
  Administrador y Cobros.
- **Cobros pendientes**: consulta `cobros.con_cobro_pendiente(polizas, dia)` para la bandeja
  "Requiere tu atención" (se conecta al integrar E7) y marca "Pendiente hoy" en el detalle.
- **Detalle**: pestaña "Bitácora de cobro" con línea de tiempo, estado, saldo y los modales de
  gestión y pago; se oculta a quien no tiene `cobros.ver`.

## Capabilities

### New Capabilities
- `bitacora-cobro`: gestiones de cobro, pagos, estado de cobro y saldo de la póliza.

### Modified Capabilities
- `control-acceso`: el Asesor comercial consulta la bitácora de cobro.

## Impact

- Nuevo: `apps/polizas/cobros.py`, migración, pruebas, `CobrosTab.tsx`,
  `e2e/specs/hu-029-bitacora-cobro.spec.ts`.
- Modificado: `apps/usuarios/permisos.py` (matriz), `apps/polizas` (modelos, `api_expediente.py`),
  `tests/test_permisos_endpoints.py`, `app/src/api/expediente.ts`, `PolizaDetailPage.tsx`,
  `app/src/test/usuario.ts`.
