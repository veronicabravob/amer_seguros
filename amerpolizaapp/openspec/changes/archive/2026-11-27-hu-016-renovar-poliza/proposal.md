# HU-016 — Renovar póliza

## Why

La renovación es el ingreso recurrente de la agencia y hoy obliga a recapturar la póliza entera.
Este cambio la vuelve una acción que hereda los datos, propone la nueva vigencia, enlaza las dos
pólizas y cierra la anterior.

## What Changes

- **Disponibilidad** de la renovación con su motivo (no renovable, motivo de no renovación, ya
  renovada, no vigente, vencida hace más de 30 días).
- **Campo** `Poliza.motivo_no_renovacion` (catálogo de motivos de HU-006), sólo de lectura aquí.
- **Endpoints** `GET /api/polizas/{id}/renovacion` (propuesta) y `POST /api/polizas/{id}/renovar`,
  con el permiso de edición de esa póliza (HU-020).
- **Emisión** por `emision.crear_poliza` con origen: RENOV, enlace, liquidación con los porcentajes
  vigentes y comisión del vendedor del año siguiente; la anterior pasa a Renovada.
- **Detalle**: acción "Renovar" (o el motivo), "Renovación de" y "Renovada por".
- **Asistente** en modo renovación en `/polizas/{id}/renovar`.

## Capabilities

### New Capabilities
- `renovacion-polizas`: renovar una póliza a partir de la anterior.

### Modified Capabilities
- `polizas`: cadena de renovaciones en el detalle.

## Impact

- Nuevo: `apps/polizas/renovacion.py`, migración, pruebas, `e2e/specs/hu-016-renovar-poliza.spec.ts`.
- Modificado: `apps/polizas` (modelo, emisión, servicios, esquemas, router),
  `PolizaDetailPage.tsx`, `PolizaCreatePage.tsx`, `api/polizas.ts`, `api/emision.ts`, `App.tsx`.
