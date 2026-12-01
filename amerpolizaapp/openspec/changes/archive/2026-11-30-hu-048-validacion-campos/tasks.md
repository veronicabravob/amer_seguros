## 1. Backend: errores y límites comunes

- [x] 1.1 Manejador global de `DataError`, `OverflowError` e `InvalidOperation` (422) sin datos en el log; pruebas con la API de pruebas
- [x] 1.2 `apps/core/limites.py`: fechas razonables, recorte, columnas normalizadas, `Busqueda`, topes
- [x] 1.3 Columnas normalizadas recortadas en todos los modelos y `normalizar_correo` ≤ 254; prueba genérica

## 2. Importación

- [x] 2.1 `valores.dinero`: 14 dígitos, NaN/infinito, redondeo dentro del manejo de errores
- [x] 2.2 Cartera: N ≤ 120, póliza aislada en su *savepoint*, contadores restaurados
- [x] 2.3 Procedencia: `clave_de_origen`, archivo y hoja recortados; `persistir` reporta `DataError`
- [x] 2.4 Motivo de anexo recortado y validado; número de póliza > 40 o sin espacio para el sufijo reportado
- [x] 2.5 Observaciones de clientes importados ≤ 2000 con aviso

## 3. Esquemas, modelos y servicios

- [x] 3.1 Esquemas con los límites del modelo y `Literal` en opciones; prueba genérica esquema → modelo
- [x] 3.2 Validadores de fecha en modelos (migraciones) y en los servicios de pagos, giros, comisiones y gestiones
- [x] 3.3 Unificación de clientes: observaciones ≤ 2000; límite en el modelo
- [x] 3.4 `q` ≤ 100 en todos los listados; topes de listas y borrador

## 4. PostgreSQL

- [x] 4.1 Pruebas que reproducen cada `DataError` (se saltan en SQLite) y corrida de `apps/importacion`, `apps/core` y las nuevas contra una instancia temporal

## 5. Frontend

- [x] 5.1 `manage.py limites_frontend` genera `app/src/data/limites.ts`; pytest verifica que coincide con los esquemas
- [x] 5.2 `maxLength`/`max` en cliente, usuario, vendedor, aseguradora, ramo, sede, catálogos, motivos y asistente de póliza

## 6. Cierre

- [x] 6.1 `docs/hu/HU-048-validacion-campos.md`
- [x] 6.2 Gate: ruff, makemigrations --check, pytest, vitest, typecheck, oxlint, openspec validate
- [x] 6.3 Archivar el cambio y fusionar las specs
