# HU-032 — Documentos obligatorios por ramo principal

## Why

La agencia exige que una póliza de autos se cargue con tres soportes: la póliza misma (PDF de la
aseguradora), la tarjeta de propiedad del vehículo y la cédula del tomador. Hoy el expediente
(HU-028) admite archivos sueltos sin tipo, así que nada impide emitir la póliza sin ellos ni
permite saber cuáles faltan en las ~280 pólizas de autos importadas del sistema anterior.

## What Changes

- **Tipo de documento en los archivos de la póliza**: lista fija Póliza, Tarjeta de propiedad,
  Cédula, Otro (vacío en los archivos anteriores). La pestaña Archivos permite elegirlo al cargar
  y lo muestra en la tabla.
- **Documentos obligatorios por ramo principal** (configurables en Configuración → Ramos
  principales con `ramos.gestionar`): subconjunto de Póliza, Tarjeta de propiedad y Cédula. Una
  migración de datos deja Autos/Vehículos con los tres (si la línea existe); las demás, sin
  ninguno.
- **Emisión con documentos** (HU-014): el asistente pide los documentos de la línea en el paso 4
  y no guarda sin ellos. El servidor también lo exige: ninguna póliza de una línea con documentos
  obligatorios se crea sin ellos, por ningún endpoint. La emisión con archivos es atómica (si algo
  falla no quedan la póliza ni archivos huérfanos). Nuevos endpoints multipart
  `POST /api/polizas/con-documentos` y `POST /api/polizas/{id}/renovar/con-documentos`; los JSON
  existentes siguen funcionando para las líneas sin documentos.
- **Cédula desde la ficha del cliente** (HU-031): si el tomador ya tiene una cédula vigente en su
  ficha, el requisito se cumple y el asistente lo indica en lugar de pedirla.
- **Renovación** (HU-016): exige los mismos documentos; la tarjeta de propiedad y la cédula de la
  póliza anterior se copian automáticamente a la nueva; la póliza nueva siempre se carga.
- **«Documentos pendientes»**: las pólizas existentes no se bloquean; el detalle lista los que
  faltan, el listado muestra una marca por fila y ofrece un filtro "Documentos pendientes".
- **Importación** (`importar_archivos`): deduce el tipo del archivo de la póliza por su nombre y,
  al volver a correr, completa el tipo de los archivos ya adjuntos que lo tengan vacío.
- **CSRF**: `multipart/form-data` también en las dos rutas nuevas de emisión.

## Capabilities

### New Capabilities
- `documentos-obligatorios`: configuración por ramo principal, exigencia al emitir y renovar,
  cédula desde el cliente, indicador y filtro de documentos pendientes, tipo inferido al importar.

### Modified Capabilities
- `archivos-poliza`: los archivos de la póliza tienen un tipo de documento opcional de lista fija.

## Impact

- Backend: `apps/catalogos` (campo `documentos_obligatorios`, migraciones `0007` y `0008`,
  semilla, esquemas), `apps/polizas` (campo `ArchivoPoliza.tipo_documento`, migración `0011`,
  nuevo `documentos.py`, `emision.py`, `renovacion.py`, `services.py`, `archivos.py`, esquemas y
  endpoints), `apps/core/adjuntos.py` (transacción sin huérfanos), `apps/usuarios/middleware.py`,
  `apps/importacion/archivos.py`, `apps/exportaciones` (filtro `documentos`),
  `tests/test_permisos_endpoints.py`.
- Frontend: `RamosPrincipalesPage`, `PolizaCreatePage` (paso 4), `PolizaDetailPage`,
  `PolizasListPage`, `ArchivosTab`, `api/emision.ts`, `api/polizas.ts`, `api/expediente.ts`,
  `api/parametros.ts`, `global.css`; nuevos `api/documentos.ts` y `DocumentosObligatorios.tsx`.
- E2E: nueva `hu-032-documentos-obligatorios.spec.ts`; las de emisión y renovación de autos
  (HU-014) cargan los documentos que ahora exige la línea; las de HU-016 y HU-018 usan Cumplimiento y no cambian.
