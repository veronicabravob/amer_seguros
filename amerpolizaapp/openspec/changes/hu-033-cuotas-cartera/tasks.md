## 1. Modelo y migración

- [ ] 1.1 `Poliza.periodicidad`, `Cuota`, `AplicacionPago`, `PagoCobro.recibido_por`/`medio` y migración 0012 reversible (D1, D4, D6); verificar con `makemigrations --check` y una prueba de ida y vuelta de la migración

## 2. Lógica de cuotas

- [ ] 2.1 `apps/polizas/cuotas.py`: periodicidad inicial, número de cuotas y vencimientos, reparto exacto, estado y mora (D1–D4); verificar con pytest (bordes: cero, centavos, residuo, una cuota, vigencias de 11/13/24 meses)
- [ ] 2.2 `sincronizar` y `asegurar` con regeneración que conserva lo pagado y no escribe si nada cambia (D5, D8); verificar con pytest
- [ ] 2.3 Generación al dar de alta (emisión, renovación, multipart, semilla) y al registrar un anexo que cambia el total; periodicidad en el asistente y en la renovación (D1); verificar con pytest de emisión, renovación y anexos
- [ ] 2.4 Pagos con quién recibió, medio y aplicación a cuotas; estado de cobro con cuotas vencidas; `con_cobro_pendiente` y bandeja (D6, D7); verificar con pytest de cobros y tablero
- [ ] 2.5 `PUT /api/polizas/{id}/periodicidad` y `GET /api/polizas/{id}/cobros` ampliado (cuotas, totales, pagos con aplicaciones); inventario de permisos; verificar con pytest de endpoints

## 3. Por cobrar, importación, avisos

- [ ] 3.1 `apps/cobros`: `GET /api/cobros/por-cobrar` con filtros, conteos, totales y paginación; sección `cobros` en la matriz (D10, D11); verificar con pytest
- [ ] 3.2 Importador: periodicidad del origen, cuotas sin pagos inventados, aviso por estado de cartera desconocido (D9); comando `generar_cuotas` simulación/`--aplicar` idempotente (D8); verificar con pytest del comando y de los mapeos
- [ ] 3.3 Aviso de cobro por vencer conectado a las cuotas, apagado por omisión (`NOTIFICACIONES_VENTANAS_COBRO_DIAS`); verificar con pytest de notificaciones

## 4. Frontend

- [ ] 4.1 Pestaña "Cartera y cobro": tabla de cuotas, totales, periodicidad (y su cambio), pagos con quién recibió, modal de pago con quién recibió, medio y cuota; verificar con Vitest
- [ ] 4.2 Menú Cobros y página Por cobrar con buscador, chips, filtros, totales y paginación, sin desplazamiento horizontal a 1280 px; verificar con Vitest
- [ ] 4.3 Periodicidad en el paso 3 del asistente y en el detalle; verificar con Vitest

## 5. Documentación y cierre

- [ ] 5.1 `docs/hu/HU-033-cuotas-cartera.md` y los esbozos HU-034 a HU-037 con alcance y criterios
- [ ] 5.2 `e2e/specs/hu-033-cuotas-cartera.spec.ts` con un `test()` por Scenario; ajustar HU-002, HU-020 y HU-029 a la sección y la pestaña nuevas
- [ ] 5.3 Gate completo (ruff, makemigrations, pytest con cobertura, oxlint, tsc, build, Vitest, openspec validate, Playwright completo)
- [ ] 5.4 Archivar el cambio y fusionar las specs
