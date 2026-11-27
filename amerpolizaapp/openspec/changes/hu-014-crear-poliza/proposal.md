# HU-014 — Crear póliza (asistente de 4 pasos)

## Why

Es el corazón del producto: el momento en que la agencia registra lo que vendió. La pantalla
`/polizas/nueva` (`app/src/pages/polizas/PolizaCreatePage.tsx`) ya tiene el asistente de cuatro
pasos del prototipo, pero con catálogos de `mockData`, sin validaciones, sin cálculo y sin
guardar nada. Con la liquidación de HU-015 en el backend, este cambio conecta el asistente al API:
valida cada paso, calcula en vivo, guarda un borrador recuperable y emite la póliza en estado
Vigente pasando por el alta común `registrar_alta` (HU-012), que convierte al Prospecto en Cliente.

## What Changes

- **Endpoints** (`polizas.crear`): `POST /api/polizas` (emitir), `GET /api/polizas/validar-numero`,
  `GET /api/polizas/asesores`, y `GET | POST | DELETE /api/polizas/borrador`.
- **Póliza**: campos del tipo Colectiva (tipo de colectivo, número de asegurados) y Agrupadora
  (criterio de agrupación, nº de pólizas a agrupar); migración `polizas/0003`.
- **Borrador**: nuevo modelo `BorradorPoliza`, uno por usuario, privado, que se guarda solo
  mientras se llena el asistente y se borra al emitir o al descartarlo.
- **Pantalla** `PolizaCreatePage.tsx` conectada al API con el mismo diseño: clientes, aseguradoras
  y ramos reales, campos por tipo, validación por paso, total estimado del backend (`/liquidar`
  con retardo), asesor asignado y resumen.

## Capabilities

### New Capabilities
- `emision-polizas`: asistente de emisión, validaciones, número único por aseguradora, total
  estimado en vivo, emisión y borrador.

### Modified Capabilities
<!-- Ninguna: el listado (HU-012) ya marca NUEVA y el detalle (HU-013) ya muestra lo guardado. -->

## Impact

**Código nuevo**
- `api/apps/polizas/emision.py`, `api/apps/polizas/tests/test_emision.py`,
  `api/apps/polizas/tests/test_emision_api.py`, migración `polizas/0003`.
- `app/src/pages/polizas/PolizaCreatePage.test.tsx`, `app/src/api/emision.ts`,
  `e2e/specs/hu-014-crear-poliza.spec.ts`.

**Código modificado**
- `api/apps/polizas/{models,schemas,api}.py`, `api/tests/test_permisos_endpoints.py`.
- `app/src/pages/polizas/PolizaCreatePage.tsx`, `e2e/specs/hu-015-calculo-prima.spec.ts` (paso 3).

**No se toca**
- Editar o renovar una póliza emitida (HU-016), anexos y archivos (E9), el vendedor como entidad
  propia (HU-017), asegurado distinto del tomador y beneficiario oneroso desde el asistente.
