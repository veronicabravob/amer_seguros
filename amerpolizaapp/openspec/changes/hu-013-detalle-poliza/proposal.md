# HU-013 — Ver detalle de póliza

## Why

El detalle es donde el asesor responde cualquier pregunta del cliente sobre su cobertura, sus
fechas y sus valores. Hoy `app/src/pages/polizas/PolizaDetailPage.tsx` muestra siempre una póliza
de `mockData.ts` (la primera si el id no existe), con valores inventados en `buildPolicyDetail`,
contadores de pestañas fijos y una actividad decorativa. Con la entidad póliza de HU-012 ya en el
backend, este cambio sirve el detalle desde el API: resumen, valores liquidados guardados,
tomador y asegurado con el beneficiario oneroso, contadores reales, actividad desde la bitácora y
"Póliza no encontrada" para un id inexistente.

## What Changes

- **Endpoints** `GET /api/polizas/{id}` (detalle con liquidación, partes, beneficiario,
  contadores y `puede_editar`) y `GET /api/polizas/{id}/actividad` (últimos eventos).
- **Comisiones (HU-020 RN-2)**: `pct_comision` y `valor_comision` llegan `null` a quien no tiene
  `comisiones.ver`; la pantalla quita la fila.
- **Edición sólo de las propias (HU-020 CA-2)**: `puede_editar` se calcula con la matriz y el
  asesor asignado; `services.exigir_edicion(usuario, poliza)` envuelve
  `verificar_permiso(usuario, "polizas.editar", propietario_id=poliza.asesor_id)` para HU-014 y
  HU-016.
- **Beneficiario oneroso**: aplica según el ramo principal (Autos y Cumplimiento); si no aplica,
  "No aplica" (CA-4).
- **Pantalla** `PolizaDetailPage.tsx` conectada al API sin `mockData`, con la vuelta al listado
  conservando los filtros (CA-6).

## Capabilities

### New Capabilities
<!-- Ninguna. -->

### Modified Capabilities
- `polizas`: detalle de la póliza, valores liquidados, tomador y asegurado, navegación y póliza
  inexistente.

## Impact

**Código nuevo**
- `api/apps/polizas/tests/test_detalle.py`, `app/src/pages/polizas/PolizaDetailPage.test.tsx`,
  `e2e/specs/hu-013-detalle-poliza.spec.ts`.

**Código modificado**
- `api/apps/polizas/{services,schemas,api}.py`.
- `app/src/api/polizas.ts`, `app/src/pages/polizas/PolizaDetailPage.tsx`,
  `app/src/data/helpers.ts` (se retira `buildPolicyDetail`).
- `e2e/specs/hu-020-roles-permisos.spec.ts`: CA-2 verifica la edición limitada con pólizas reales.

**No se toca**
- El contenido de Anexos, Archivos, Bitácora de cobro, Historial y Siniestros (HU-027..030), el
  cálculo de la liquidación (HU-015) y las acciones Editar, Renovar y Descargar (HU-014, HU-016).
