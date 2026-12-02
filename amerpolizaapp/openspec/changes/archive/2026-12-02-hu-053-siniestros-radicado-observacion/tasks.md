## 1. Backend

- [x] 1.1 `Siniestro.numero_radicado`/`observacion`, `EdicionSiniestro` y migración `0020_hu053_radicado_y_observacion_siniestro`
- [x] 1.2 `siniestros.registrar` con radicado y observación; `actualizar_gestion` con traza y evento
- [x] 1.3 `PATCH /api/siniestros/{id}`; `SiniestroOut` con `numero_radicado`, `observacion` y `ediciones`
- [x] 1.4 pytest: registro, cambios con traza, sólo lo que llega, vaciar, límites, permisos, inmutabilidad, historial y API; matriz de permisos y esquema → modelo

## 2. Frontend

- [x] 2.1 Columnas «N.º radicado» y «Observación» (recortada con «Ver más»)
- [x] 2.2 Diálogo de gestión con historial; consulta sin permiso; radicado al registrar
- [x] 2.3 Vitest de la pestaña Siniestros

## 3. E2E

- [x] 3.1 `e2e/specs/hu-053-siniestros-radicado.spec.ts`: un `test()` por escenario

## 4. Cierre

- [x] 4.1 `docs/hu/HU-053-siniestros-radicado-observacion.md`
- [x] 4.2 Gate: ruff, makemigrations --check, pytest, tsc, oxlint, vitest, e2e
- [x] 4.3 Archivar el cambio y fusionar las specs
