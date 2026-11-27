## 1. Backend

- [x] 1.1 Agregar `Ramo.aplica_iva` (migración `catalogos/0003`), su campo en `RamoIn`/`RamoOut` y apagarlo en Vida en la semilla
- [x] 1.2 Implementar `apps/polizas/liquidacion.py` (D1–D8) con pruebas de borde: IVA 0 %, modo neta y total, redondeo de 0,5, gastos con y sin IVA, retenciones combinadas, tope de retenciones, prima mínima, cero y negativa; 100 % de ramas
- [x] 1.3 Guardar retenciones y comisión neta en `Poliza` (migración `polizas/0002` con copia de la comisión), exponerlas en el detalle con el filtro de `comisiones.ver`
- [x] 1.4 Exponer `POST /api/polizas/liquidar` (D9); verificar contrato: 200, 401, 403 (Cobros), 422 (prima, ramo, aseguradora), comisión `null` para el asesor
- [x] 1.5 Reemplazar el cálculo de la semilla por el servicio (modo total) y sembrar retenciones de ejemplo en Berkley

## 2. Frontend

- [x] 2.1 `liquidarPoliza()` y tipos en `app/src/api/polizas.ts`; `pesos()` en `helpers.ts`; `aplica_iva` en `ramos.ts`
- [x] 2.2 Interruptor "Aplica IVA a la prima" en `RamoFormPage.tsx`
- [x] 2.3 Filas de retenciones y comisión neta en la tarjeta del detalle; Vitest

## 3. Cierre

- [x] 3.1 `e2e/specs/hu-015-calculo-prima.spec.ts` con un `test()` por Scenario
- [ ] 3.2 Gate: ruff, makemigrations, pytest con cobertura, lint, tsc, Vitest, build, `openspec validate --strict` y la suite e2e completa
- [ ] 3.3 Archivar el cambio y fusionar las specs
