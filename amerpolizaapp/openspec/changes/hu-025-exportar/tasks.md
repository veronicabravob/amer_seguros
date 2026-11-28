## 1. Backend

- [ ] 1.1 `uv add openpyxl`; acción de bitácora `exportar` y migración `core.0004` (D7)
- [ ] 1.2 `polizas_filtradas` y `clientes_filtrados` con el filtro y el orden del listado
- [ ] 1.3 `apps/exportaciones`: columnas por rol (D4), XLSX/CSV con neutralización de fórmulas (D5), servicio con vacío, límite y auditoría (D3, D6, D7); pytest
- [ ] 1.4 `POST /api/exportar/polizas` y `POST /api/exportar/clientes` (D2); inventario de permisos de HU-020

## 2. Frontend

- [ ] 2.1 `descargar()` en `api/client.ts` y `api/exportar.ts` con Vitest
- [ ] 2.2 `DialogoExportar` y botones "Exportar" en la barra de herramientas y en la barra de acciones de pólizas y clientes (D8) con Vitest

## 3. Cierre

- [ ] 3.1 `e2e/specs/hu-025-exportar.spec.ts` con un `test()` por Scenario verificable en pantalla
- [ ] 3.2 Gate: ruff, makemigrations, pytest con cobertura, lint, tsc, Vitest, build, `openspec validate --strict` y la suite e2e completa
- [ ] 3.3 Archivar el cambio, crear la spec `exportaciones` y fusionar `control-acceso`
