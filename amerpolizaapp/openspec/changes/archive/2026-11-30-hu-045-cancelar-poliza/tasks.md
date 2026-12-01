## 1. Backend

- [x] 1.1 Campos de la cancelación en `Poliza` (migración 0015) y contador de uso del motivo (D1)
- [x] 1.2 Permiso `polizas.cancelar` sólo para el Administrador (D3); verificar con pytest de la matriz
- [x] 1.3 `cancelacion.py`: disponibilidad, validaciones, cancelación atómica con bitácora (D2); `POST /api/polizas/{id}/cancelar`; detalle con `cancelar`, `puede_cancelar` y `cancelacion`; verificar con pytest
- [x] 1.4 Chip `cancelada` en el listado y sus conteos; efectos en cuotas, renovación y anexos (D5); verificar con pytest

## 2. Frontend

- [x] 2.1 `CancelarPolizaDialogo` (fecha, motivo, observación, sin motivos) y botón en el detalle (D6); verificar con vitest
- [x] 2.2 Aviso de póliza cancelada en el detalle y chip «Canceladas» en el listado; verificar con vitest

## 3. Cierre

- [x] 3.1 E2E `hu-045-cancelar-poliza.spec.ts` (un test por escenario)
- [x] 3.2 `docs/hu/HU-045-cancelar-poliza.md`
- [x] 3.3 Gate (ruff, makemigrations, pytest, vitest, typecheck, oxlint, openspec validate)
- [x] 3.4 Archivar el cambio y fusionar las specs
