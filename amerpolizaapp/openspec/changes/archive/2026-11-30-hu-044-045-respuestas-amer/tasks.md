## 1. HU-044

- [x] 1.1 Número único por aseguradora en `emision`, `validar-numero` y el asistente (D1); pytest y vitest
- [x] 1.2 Migración `catalogos/0010` del contrato en Cumplimiento y su prueba (D2)
- [x] 1.3 La renovación copia el contrato (D3); pytest

## 2. HU-045

- [x] 2.1 `CancelacionPoliza` y migración `polizas/0016` con paso de datos y su prueba (D4)
- [x] 2.2 Devolución a prorrata y ajuste de comisión: cálculo, propuesta, registro, detalle e historial (D5); pytest y vitest
- [x] 2.3 Reactivar: servicio, endpoint, diálogo y botón (D6); pytest y vitest

## 3. Cierre

- [x] 3.1 E2E de HU-044 y HU-045 actualizados (un test por escenario nuevo)
- [x] 3.2 HU-044 y HU-045 actualizadas con las respuestas y las nuevas preguntas abiertas
- [x] 3.3 Gate (ruff, makemigrations, pytest, vitest, typecheck, oxlint, openspec validate)
- [x] 3.4 Archivar el cambio y fusionar las specs
