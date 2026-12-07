## 1. Backend

- [x] 1.1 `edicion.datos_para_editar` y `GET /api/polizas/{id}/edicion` (valores, prima inicial, opciones, bloqueos; D1, D6); verificar con pytest
- [x] 1.2 `edicion.editar` y `PATCH /api/polizas/{id}`: mezcla parcial, validaciones de la emisión, número único (D1, D2); verificar con pytest
- [x] 1.3 Re-liquidación de la prima inicial + anexos y comisión del vendedor (`comisiones.recalcular_congelada`) (D3, D5); verificar con pytest
- [x] 1.4 Cuotas, vendedor, sede, cuenta dueña y efectos secundarios (D4, D5, D7); verificar con pytest
- [x] 1.5 Bloqueos 409 (D6); verificar con pytest
- [x] 1.6 Evento de historial con los cambios (D8) y permisos (403, alcance); verificar con pytest

## 2. Frontend

- [x] 2.1 `api/edicion.ts` (tipos, carga, cuerpo del PATCH, validación); verificar con vitest
- [x] 2.2 `PolizaEditPage` en `/polizas/:id/editar`, botón «Editar» del detalle y etiquetas del historial; verificar con vitest

## 3. Cierre

- [x] 3.1 E2E `hu-056-editar-poliza.spec.ts` (emitir, editar vendedor y prima, ver detalle, historial y cuotas)
- [x] 3.2 `docs/hu/HU-056-editar-poliza.md`
- [x] 3.3 Gate (ruff, makemigrations, pytest, vitest, tsc, oxlint, openspec validate)
- [x] 3.4 Archivar el cambio y fusionar las specs
