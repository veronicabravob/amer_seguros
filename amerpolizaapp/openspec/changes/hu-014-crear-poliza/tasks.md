## 1. Backend

- [ ] 1.1 Campos por tipo en `Poliza` y modelo `BorradorPoliza` (migración `polizas/0003`)
- [ ] 1.2 `apps/polizas/emision.py`: `crear_poliza` (D2, D3), `validar_numero`, `asesores_asignables` y borrador (D5); pruebas de vigencia, unicidad, obligatorios por tipo, catálogos, asesor, liquidación, Prospecto → Cliente y borrado del borrador
- [ ] 1.3 Endpoints `POST /api/polizas`, `GET validar-numero`, `GET asesores`, `GET|POST|DELETE borrador`; contrato 201/401/403/409/422 y matriz de permisos

## 2. Frontend

- [ ] 2.1 `app/src/api/emision.ts` con tipos, llamadas, validación por paso y mapa campo → paso
- [ ] 2.2 Reescribir `PolizaCreatePage.tsx` sobre el API (D4–D6) sin `mockData`; Vitest de CA-1 a CA-8

## 3. Cierre

- [ ] 3.1 `e2e/specs/hu-014-crear-poliza.spec.ts` (un `test()` por Scenario) y paso 3 en `hu-015-calculo-prima.spec.ts`
- [ ] 3.2 Gate: ruff, makemigrations, pytest con cobertura, lint, tsc, Vitest, build, `openspec validate --strict` y la suite e2e completa
- [ ] 3.3 Archivar el cambio y crear la spec `emision-polizas`
