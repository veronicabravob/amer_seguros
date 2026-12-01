## 1. Backend

- [x] 1.1 Campos del representante en `Cliente`, normalización y migración `0004_representante_legal` (D1); `makemigrations --check`
- [x] 1.2 Esquemas de entrada y salida, `CAMPOS_EDITABLES`, limpieza para persona y validaciones (D2, D3, D5); verificar con pytest
- [x] 1.3 Búsqueda del listado por el documento del representante (D4); verificar con pytest
- [x] 1.4 Unificación: persona no recibe representante, lo distinto a observaciones (D3); verificar con pytest

## 2. Frontend

- [x] 2.1 `api/clientes.ts`: tipos, valores vacíos, cuerpo, validación local y etiquetas de la actividad; verificar con vitest
- [x] 2.2 Sección «Representante legal» en el alta y la edición de Empresa y Consorcio (D6); verificar con vitest
- [x] 2.3 Bloque «Representante legal» en la ficha (D6); verificar con vitest

## 3. E2E y cierre

- [x] 3.1 `e2e/specs/hu-043-representante-legal.spec.ts`: un `test()` por escenario de la spec
- [x] 3.2 `docs/hu/HU-043-representante-legal.md`
- [x] 3.3 Gate: ruff, makemigrations, pytest, vitest, typecheck, oxlint, e2e de la HU y `openspec validate`
- [x] 3.4 Archivar el cambio y fusionar las specs
