## 1. Backend `apps/clientes`

- [ ] 1.1 Crear la app y el modelo `Cliente` (D1) con su migración, la unicidad del documento y el registro en `INSTALLED_APPS`; verificar que `makemigrations --check` no reporta pendientes
- [ ] 1.2 Crear `permisos.py` con las tuplas de roles (D4)
- [ ] 1.3 Implementar `services.listar_clientes` con búsqueda, filtros, contadores, ciudades y paginación (D2) y los puntos de extensión `contar_polizas` / `anotar_conteo_polizas` / `clientes_seleccionables` (D3, D5); verificar con pruebas de cada filtro, su combinación, contadores, paginación y monkeypatch del conteo
- [ ] 1.4 Exponer `GET /api/clientes` y montarlo en `config/api.py`; verificar con pruebas de contrato (200, 401, 422)
- [ ] 1.5 Crear `apps/clientes/seed.py` (`sembrar`, `limpiar`) con los 12 clientes anonimizados; verificar idempotencia

## 2. Frontend

- [ ] 2.1 Crear `app/src/api/clientes.ts` (tipos, llamada, iniciales y clases por tipo/estado); verificar con Vitest
- [ ] 2.2 Conectar `ClientesListPage.tsx` al API: buscador, chips, tipo, ciudad, paginación, vacío con "Limpiar filtros", filas atenuadas; verificar con Vitest

## 3. Cierre

- [ ] 3.1 Escribir `e2e/specs/hu-008-listar-clientes.spec.ts` con un `test()` por Scenario
- [ ] 3.2 Gate: ruff, makemigrations, pytest con cobertura, lint, tsc, Vitest, build y e2e
- [ ] 3.3 Archivar el cambio y crear `openspec/specs/clientes/spec.md`
