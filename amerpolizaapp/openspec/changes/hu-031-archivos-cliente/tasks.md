## 1. Backend

- [x] 1.1 Extraer `apps/core/adjuntos.py` y hacer que HU-028 lo use sin cambiar su comportamiento (D2)
- [x] 1.2 Modelo `ArchivoCliente` y migración aditiva `clientes/0003_archivo_cliente` (D1)
- [x] 1.3 `apps/clientes/archivos.py`: carga con tipo de documento, listado, descarga y eliminación lógica con permisos y bitácora (D3–D5)
- [x] 1.4 Endpoints, CSRF multipart en `POST /api/clientes/{id}/archivos` (D6) e inventario de permisos
- [x] 1.5 Pruebas pytest de servicio, endpoints, permisos y CSRF

## 2. Frontend

- [ ] 2.1 Extraer `ArchivosAdjuntos` de la pestaña Archivos de la póliza (D7)
- [ ] 2.2 Sección "Archivos del cliente" en la ficha con contador, tipo de documento y permisos por `usePuede()`; verificar con Vitest

## 3. Cierre

- [ ] 3.1 `e2e/specs/hu-031-archivos-cliente.spec.ts` con un `test()` por Scenario
- [ ] 3.2 Gate completo
- [ ] 3.3 Archivar el cambio y fusionar las specs
