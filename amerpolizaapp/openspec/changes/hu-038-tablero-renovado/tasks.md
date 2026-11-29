## 1. Backend

- [ ] 1.1 `apps/tablero/services.py`: `resumen(usuario)` con indicadores, producción de 12 meses, renovaciones, cartera por edades, composición y «Para hoy» (D1–D7, D9); eliminar `atencion`, `ver_todo`, `renovaciones_en_curso` y `cartera_por_ramo`; verificar con pytest
- [ ] 1.2 `schemas.py` y `api.py`: `GET /api/dashboard/resumen`; eliminar `/kpis`, `/atencion`, `/produccion` y `/cartera-ramo`; inventario de permisos de endpoints; verificar con pytest
- [ ] 1.3 Pruebas: reglas de cada bloque, permisos (comisiones, cobros, vendedor), alcance del asesor, base vacía y número fijo de consultas

## 2. Frontend

- [ ] 2.1 `api/tablero.ts` con el contrato nuevo; eliminar lo de la bandeja
- [ ] 2.2 `DashboardPage`: indicadores, producción, Para hoy, renovaciones, cartera por edades y composición, con estados vacíos y de error; eliminar «Actividad reciente»; verificar con Vitest
- [ ] 2.3 Estilos del tablero y marco responsive (D8) en `global.css`

## 3. E2E

- [ ] 3.1 `e2e/specs/hu-038-tablero-renovado.spec.ts` con un `test()` por Scenario; eliminar las de HU-021, HU-022 y HU-023; ajustar HU-029 y HU-033

## 4. Documentación

- [ ] 4.1 `docs/hu/HU-038-tablero-renovado.md`, índice de HU y backlog

## 5. Cierre

- [ ] 5.1 Capturas a 1366×768, 1920×1080 y 390×844 como administrador y asesor (fuera del repositorio)
- [ ] 5.2 Gate completo (ruff, makemigrations, pytest con cobertura, oxlint, tsc, build, Vitest, openspec validate, Playwright)
- [ ] 5.3 Medir el número de consultas y el tiempo de `/api/dashboard/resumen` sobre la base migrada
- [ ] 5.4 Archivar el cambio y fusionar las specs
