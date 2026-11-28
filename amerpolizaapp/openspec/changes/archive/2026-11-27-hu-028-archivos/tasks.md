## 1. Backend

- [x] 1.1 `MEDIA_ROOT` configurable fuera del repositorio y `.gitignore` (D1)
- [x] 1.2 Modelo `ArchivoPoliza` y migración (D2)
- [x] 1.3 `archivos.py`: validación de tipo por contenido y tamaño (D3), carga, descarga y eliminación lógica con permisos (D4–D6); verificar con pytest en carpetas temporales
- [x] 1.4 CSRF con multipart sólo en la ruta de carga (D7); endpoints (D8) e inventario de permisos

## 2. Frontend

- [x] 2.1 `pedir` con `FormData`; pestaña "Archivos" con carga, tabla, descarga y eliminación; verificar con Vitest

## 3. Cierre

- [x] 3.1 `e2e/specs/hu-028-archivos.spec.ts` con un `test()` por Scenario y archivos ficticios en `e2e/fixtures/`
- [x] 3.2 Gate completo
- [x] 3.3 Archivar el cambio y fusionar las specs
