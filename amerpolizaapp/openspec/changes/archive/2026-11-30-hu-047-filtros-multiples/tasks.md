## 1. Base común

- [x] 1.1 `apps/core/filtros.py` (D1, D2) con pruebas de convención, validación y `__in` / `exclude`
- [x] 1.2 `components/filtros/` (`FiltroMultiple`, `seleccion.ts`, `LimpiarFiltros`), `Chips` múltiple y `api/cache.ts`, con vitest

## 2. Pantallas que no tocan otros equipos

- [x] 2.1 Tablero: filtros en `resumen`, `GET /api/dashboard/opciones` y filtros en `DashboardPage` (D6)
- [x] 2.2 Cobros › Por cobrar: estado, aseguradora y vendedor múltiples
- [x] 2.3 Cobros › Recibos: estado y sede múltiples
- [x] 2.4 Cobros › Por pagar (giros) y Comisiones (pagos recibidos): aseguradora múltiple, en la URL
- [x] 2.5 Clientes: estado, tipo y ciudad múltiples, en la URL
- [x] 2.6 Configuración › Usuarios: perfil múltiple, en la URL

## 3. Pólizas y exportación (al final, en commits propios)

- [x] 3.1 Pólizas: estado, aseguradora y ramo múltiples
- [x] 3.2 Exportaciones (HU-025): los mismos filtros de pólizas y clientes

## 4. Verificación y cierre

- [x] 4.1 Specs e2e existentes actualizadas al filtro nuevo y spec `hu-047-filtros-multiples`
- [x] 4.2 Gate: ruff, makemigrations --check, pytest, vitest, typecheck, oxlint, e2e de los filtros
- [x] 4.3 `docs/hu/HU-047-filtros-multiples.md` con el inventario
- [x] 4.4 Archivar el cambio y fusionar las specs
