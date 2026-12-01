## 1. Backend

- [x] 1.1 `exportaciones/api.py`: `desde`, `hasta` y `fecha` en los filtros de pólizas (D1)
- [x] 1.2 `exportaciones/services.py`: rango sobre la consulta, 422 si `desde > hasta`, nombre del archivo con el rango y auditoría (D1, D3, D6); verificar con pytest
- [x] 1.3 `exportaciones/columnas.py`: columnas de cifras y ramo principal (D4, D5); verificar con pytest

## 2. Frontend

- [x] 2.1 `DialogoExportar`: rango Desde/Hasta y fecha, validación y alcance (D7, D8); `PolizasListPage` lo habilita; verificar con vitest
- [x] 2.2 E2E `e2e/specs/hu-042-exportar-por-fechas.spec.ts`

## 3. Documentación y cierre

- [x] 3.1 `docs/hu/HU-042-exportar-por-fechas.md`
- [x] 3.2 Gate (ruff, makemigrations, pytest, vitest, typecheck, oxlint, openspec validate)
- [x] 3.3 Archivar el cambio y fusionar las specs
