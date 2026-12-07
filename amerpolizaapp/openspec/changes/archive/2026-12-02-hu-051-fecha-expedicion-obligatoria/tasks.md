## 1. Backend

- [x] 1.1 `emision.campos_faltantes`: `fecha_expedicion` obligatoria con su mensaje y año 1900–2100; sin `expedicion_por_defecto`
- [x] 1.2 `PolizaIn.fecha_expedicion` documentada como obligatoria
- [x] 1.3 pytest: emisión, API (JSON y multipart) y renovación sin fecha → 422; fecha capturada se respeta; igual al inicio se acepta; datos de prueba de emisión con fecha

## 2. Frontend

- [x] 2.1 `validarPaso(4)`: obligatoria y no posterior al inicio
- [x] 2.2 Paso 4: asterisco, sin autollenado, `max` al inicio de la vigencia
- [x] 2.3 Vitest del asistente (emisión, error de API, renovación, documentos) con la fecha capturada

## 3. E2E

- [x] 3.1 `e2e/specs/hu-051-fecha-expedicion.spec.ts`: un `test()` por escenario
- [x] 3.2 Recorridos de emisión y renovación existentes (HU-014, 016, 018, 030, 032, 033, 044) capturan la fecha

## 4. Cierre

- [x] 4.1 `docs/hu/HU-051-fecha-expedicion-obligatoria.md`
- [x] 4.2 Gate: ruff, pytest, tsc, oxlint, vitest, e2e
- [x] 4.3 Archivar el cambio y fusionar las specs
