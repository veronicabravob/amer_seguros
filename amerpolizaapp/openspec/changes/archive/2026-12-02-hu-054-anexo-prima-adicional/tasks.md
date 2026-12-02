## 1. Backend

- [x] 1.1 Modelo `Anexo` (fecha de expedición, fecha de inicio, montos con signo) y migraciones 0019 (esquema) y 0020 (datos, reversible); verificar con `makemigrations --check` y `test_migracion_anexos.py`
- [x] 1.2 `anexos.registrar`: tipo de movimiento, liquidación del anexo, suma a la póliza, validaciones de fechas y devolución (D2, D3); verificar con `test_anexos.py`
- [x] 1.3 `cuotas.sincronizar`: cuota del anexo con la póliza pagada (D4); verificar con pytest de cuotas
- [x] 1.4 Detalle (`anexos_valores`) y esquemas del API; verificar con pytest del endpoint
- [x] 1.5 Tablero: primas y comisiones del mes y serie con anexos (D5); verificar con pytest del tablero
- [x] 1.6 Exportación: «Tipo de registro», «Motivo del anexo», cifras iniciales y filas de anexos (D5); verificar con pytest de exportaciones
- [x] 1.7 Cancelación: prorrata por anexo (D6); verificar con pytest de cancelación
- [x] 1.8 Importación: campo `fecha_inicio` y `fecha_expedicion` del anexo importado; verificar con pytest de importación

## 2. Frontend

- [x] 2.1 Tipos y llamadas de anexos; diálogo con tipo de movimiento, fechas y vista previa; tabla con prima con signo; verificar con vitest
- [x] 2.2 Resumen con «Prima inicial», «Anexos (+/−)» y «Prima total»; verificar con vitest

## 3. Cierre

- [x] 3.1 E2E `hu-054-anexo-prima-adicional.spec.ts` (un test por escenario) y `hu-027-anexos.spec.ts` al día
- [x] 3.2 `docs/hu/HU-054-anexo-prima-adicional.md`
- [x] 3.3 Gate (ruff, makemigrations, pytest, vitest, tsc, oxlint, openspec validate)
- [x] 3.4 Archivar el cambio y fusionar las specs
