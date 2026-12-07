## 1. Backend

- [x] 1.1 Modelo `RiesgoPoliza`, `ArchivoPoliza.riesgo` y Empresarial (migración 0019); `riesgos_con_placa` en el ramo principal y en `RamoOut` (D1, D2)
- [x] 1.2 `riesgos.py`: normalización y validación; emisión con riesgos (suma, asegurados, 422 por ruta) y tarjeta no exigida en la colectiva (D3, D4); verificar con pytest
- [x] 1.3 Listar, agregar, retirar, tarjeta y Excel con sus rutas, permisos, historial y contador (D5–D7); verificar con pytest
- [x] 1.4 Renovación con los riesgos activos y sus tarjetas (D8); límites y `limites_frontend` (HU-048); verificar con pytest

## 2. Frontend

- [x] 2.1 `RiesgosColectiva` en el paso 2, prima de la suma en el paso 3, número de asegurados derivado, borrador y renovación (D9); verificar con vitest
- [x] 2.2 Pestaña `RiesgosTab` (chips, búsqueda, agregar, retirar, tarjeta, Excel, aviso de anexo); verificar con vitest

## 3. Cierre

- [x] 3.1 E2E `hu-050-riesgos-colectiva.spec.ts` (un test por escenario)
- [x] 3.2 `docs/hu/HU-050-riesgos-colectiva.md`
- [x] 3.3 Gate (ruff, makemigrations, pytest, vitest, typecheck, oxlint, openspec validate)
- [x] 3.4 Archivar el cambio y fusionar las specs
