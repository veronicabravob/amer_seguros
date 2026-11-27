## 1. Backend

- [ ] 1.1 Crear la app `apps.polizas` con el modelo `Poliza`, su `QuerySet` (`en_vigor`, `de_cliente`) y la migración (D1); verificar con pruebas de las reglas del modelo y la unicidad del número por aseguradora
- [ ] 1.2 Implementar `vigencia.py` (D2) y las marcas NUEVA/RENOV (D3); verificar con pruebas de borde: vence hoy, vencida hace un día, año bisiesto, vigencia de un día, antes del inicio
- [ ] 1.3 Implementar `services.polizas_visibles`, `listar_polizas`, `resumen` y `registrar_alta` (D4–D6); verificar filtros, conteos, paginación, alcance por sede y la transición Prospecto → Cliente
- [ ] 1.4 Exponer `GET /api/polizas` y `GET /api/polizas/resumen`; verificar el contrato (200, 401, 422)
- [ ] 1.5 Conectar los puntos de extensión de clientes, aseguradoras, ramos y sedes (D6); verificar cada uno con pólizas reales
- [ ] 1.6 Semilla de 12 pólizas con fechas relativas a hoy (D8); verificar que es idempotente y que cubre los cuatro chips

## 2. Frontend

- [ ] 2.1 Crear `app/src/api/polizas.ts` con el listado, la clase del estado y los parámetros de la URL
- [ ] 2.2 Conectar `PolizasListPage.tsx` al API (D7); verificar con Vitest chips, selectores, vistas, marcas, navegación, estado vacío y paginación

## 3. Cierre

- [ ] 3.1 Escribir `e2e/specs/hu-012-listar-polizas.spec.ts` con un `test()` por Scenario y reemplazar las respuestas simuladas de pólizas de HU-010 CA-2 y HU-011 CA-2/CA-4 por datos reales
- [ ] 3.2 Gate: ruff, makemigrations, pytest con cobertura, lint, tsc, Vitest, build, `openspec validate --strict` y la suite e2e completa
- [ ] 3.3 Archivar el cambio y crear `openspec/specs/polizas/spec.md`
