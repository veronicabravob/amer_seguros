## 1. Backend

- [x] 1.1 Ampliar `services.buscar_texto` con documento, asegurado y aseguradora (D1, D2); verificar con pruebas de normalización (mayúsculas, acentos, puntos del documento) y del predicado de coincidencia, y de la intersección con los filtros

## 2. Frontend

- [x] 2.1 Crear `useBusquedaAplicada` con retardo de 300 ms y mínimo de 2 caracteres (D3); verificar con Vitest y temporizadores falsos
- [x] 2.2 Conectar el listado a la búsqueda aplicada, con el estado vacío de la búsqueda (D5), y etiquetar el campo de la barra superior con Enter hacia `/polizas` (D6); verificar con Vitest

## 3. Cierre

- [x] 3.1 Escribir `e2e/specs/hu-003-busqueda-global.spec.ts` con un `test()` por Scenario, sin `waitForTimeout`
- [x] 3.2 Gate: ruff, makemigrations, pytest con cobertura, lint, tsc, Vitest, build, `openspec validate --strict` y la suite e2e completa
- [x] 3.3 Archivar el cambio y crear `openspec/specs/busqueda-global/spec.md`
