## 1. Base común

- [ ] 1.1 `apps/core/filtros.py` (D1, D2) con pruebas de convención, validación y `__in` / `exclude`
- [ ] 1.2 `components/filtros/` (`FiltroMultiple`, `seleccion.ts`, `LimpiarFiltros`), `Chips` múltiple y `api/cache.ts`, con vitest

## 2. Pantallas que no tocan otros equipos

- [ ] 2.1 Tablero: filtros en `resumen`, `GET /api/dashboard/opciones` y filtros en `DashboardPage` (D6)
- [ ] 2.2 Cobros › Por cobrar: estado, aseguradora y vendedor múltiples
- [ ] 2.3 Cobros › Recibos: estado y sede múltiples
- [ ] 2.4 Cobros › Por pagar (giros) y Comisiones (pagos recibidos): aseguradora múltiple, en la URL
- [ ] 2.5 Clientes: estado, tipo y ciudad múltiples, en la URL
- [ ] 2.6 Configuración › Usuarios: perfil múltiple, en la URL

## 3. Pólizas y exportación (al final, en commits propios)

- [ ] 3.1 Pólizas: estado, aseguradora y ramo múltiples
- [ ] 3.2 Exportaciones (HU-025): los mismos filtros de pólizas y clientes

## 4. Verificación y cierre

- [ ] 4.1 Specs e2e existentes actualizadas al filtro nuevo y spec `hu-047-filtros-multiples`
- [ ] 4.2 Gate: ruff, makemigrations --check, pytest, vitest, typecheck, oxlint, e2e de los filtros
- [ ] 4.3 `docs/hu/HU-047-filtros-multiples.md` con el inventario
- [ ] 4.4 Archivar el cambio y fusionar las specs
