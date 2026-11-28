## 1. Backend

- [x] 1.1 `TipoDocumentoPoliza`, `RamoPrincipal.documentos_obligatorios`, `ArchivoPoliza.tipo_documento` y migraciones `catalogos/0007`, `catalogos/0008` (datos de Autos/Vehículos) y `polizas/0011`, reversibles y probadas (D1, D2)
- [x] 1.2 Esquemas y semilla del ramo principal con los documentos obligatorios (D2)
- [x] 1.3 `apps.core.adjuntos.atomico()` y `copiar()`: transacción que borra los archivos escritos si se revierte (D3)
- [x] 1.4 `apps/polizas/documentos.py`: requeridos, verificación, adjuntar, pendientes por póliza y por página, condición SQL del filtro (D4–D6)
- [x] 1.5 Emisión y renovación con documentos, endpoints multipart, `documentos-requeridos`, CSRF e inventario de permisos (D3–D5)
- [x] 1.6 Detalle, listado y filtro con documentos pendientes; tipo de documento en la carga suelta (D1, D6)
- [x] 1.7 `importar_archivos`: tipo deducido y completado al reimportar (D8)
- [x] 1.8 Pruebas pytest de modelo, migraciones, servicios, endpoints, CSRF, atomicidad e importación

## 2. Frontend

- [x] 2.1 Ramos principales: columna e interruptores de documentos obligatorios
- [x] 2.2 Asistente (emisión y renovación): tarjeta de documentos del paso 4 y envío multipart
- [x] 2.3 Detalle con «Documentos pendientes», listado con marca y filtro, tipo de documento en la pestaña Archivos
- [x] 2.4 Pruebas Vitest

## 3. Cierre

- [x] 3.1 `e2e/specs/hu-032-documentos-obligatorios.spec.ts` (un `test()` por Scenario de interfaz) y ajuste de las E2E de emisión y renovación de autos
- [x] 3.2 `docs/hu/HU-032-documentos-obligatorios.md`
- [x] 3.3 Gate completo
- [x] 3.4 Archivar el cambio y fusionar las specs
