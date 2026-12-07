## 1. Backend

- [x] 1.1 Regla dinámica de la cédula del tomador en `requeridos`, `verificar`, `pendientes`, `pendientes_por_poliza` y `condicion_pendientes` (D1), sin N+1; verificar con pytest
- [x] 1.2 Origen `otra_poliza` en el esquema de `documentos-requeridos`; verificar con pytest del endpoint
- [x] 1.3 Copia a la ficha al cargar la cédula en la emisión, la renovación y la pestaña Archivos (D2); verificar con pytest
- [x] 1.4 Comando `copiar_cedulas_a_ficha` con simulación y `--aplicar` (D3); verificar con pytest

## 2. Frontend

- [x] 2.1 Origen `otra_poliza` y su texto en el paso 4; verificar con vitest

## 3. Cierre

- [x] 3.1 E2E `hu-057-cedula-una-vez.spec.ts`, un test por escenario
- [x] 3.2 `docs/hu/HU-057-cedula-una-vez.md`
- [x] 3.3 Gate (ruff, makemigrations, pytest, vitest, tsc, oxlint, openspec validate)
- [x] 3.4 Archivar el cambio y fusionar las specs
