# HU-048 — Validación de campos y límites de entrada

## Why

Las pruebas corren en SQLite, que no aplica `max_length` ni `max_digits`; producción corre en
PostgreSQL, que sí. Un dato que no cabe en su columna lanzaba `django.db.DataError`, que ningún
manejador traducía: el usuario veía un 500. Una auditoría encontró además huecos en la importación
(una celda mala revertía toda la corrida de cartera), columnas normalizadas que pueden quedar más
largas que su origen, esquemas del API más laxos que el modelo, fechas absurdas (año 1 o 9999),
búsquedas y listas sin tope, y formularios del frontend sin `maxLength`.

## What Changes

- **Manejador global**: `DataError`, `OverflowError` y `decimal.InvalidOperation` → 422
  `entrada_invalida` con un mensaje entendible; al log sólo va la ruta y el tipo de error.
- **Importación de cartera**: montos de hasta 14 dígitos (el redondeo dentro del manejo de
  errores, NaN e infinito rechazados), «n/N» con N ≤ 120 y cada póliza en su propio *savepoint*:
  la que falla queda reportada y el resto sigue (también en la simulación).
- **Procedencia** (`RegistroImportado`): identificador largo → comienzo + huella SHA-1 (único y
  estable), archivo y hoja recortados; `persistir` reporta un `DataError` en lugar de caerse.
- **Motivos de anexo importados**: nombre recortado a 120 y guardado con validación completa.
- **Columnas normalizadas**: se recortan al ancho de su columna (`ß` → `ss` puede alargarlas);
  `normalizar_correo` no pasa de 254. Prueba genérica sobre todos los modelos.
- **Número de póliza importado**: más de 40 caracteres, o sin espacio para el sufijo « (n)» de un
  repetido, se reporta como error (no se recorta).
- **Unificación e importación de clientes**: observaciones a máximo 2000 (lo recortado queda en la
  bitácora o en la procedencia); el modelo valida también el límite.
- **Esquemas**: los de entrada igualan los límites del modelo (`max_length`, `max_digits`,
  `decimal_places`, topes de enteros) y usan opciones cerradas (`Literal`) donde el modelo tiene
  opciones (gestión de cobro, pago de cuota, tipo de colectivo, criterio de agrupación). Prueba
  genérica esquema → modelo.
- **Fechas**: año entre 1900 y 2100 en fechas de clientes, pagos, recibos, giros, pagos de
  comisiones y gestiones de cobro; la fecha de nacimiento además no puede ser futura.
- **Búsquedas y listas**: `q` ≤ 100 caracteres en todos los listados; cuotas de giros y pagos de
  comisiones ≤ 2000; comisiones de un ramo ≤ 100; borrador de póliza ≤ 64 KB.
- **Frontend**: `app/src/data/limites.ts` con los límites (verificado por una prueba contra la
  lista que exporta el backend) y `maxLength`/`max` en los formularios de cliente, usuario,
  vendedor, aseguradora, ramo, sede, catálogos simples, motivos y el asistente de póliza.

## Capabilities

### New Capabilities

- `validacion-entrada`: límites de entrada comunes del API, la importación y los formularios.

### Modified Capabilities

(ninguna: las reglas de cada módulo no cambian; sólo sus límites)

## Impact

- Backend: `config/api.py`, `apps/core/limites.py` (nuevo), esquemas de catálogos, clientes,
  cobros, comisiones, parámetros, pólizas y sedes; modelos de clientes, cobros y pólizas
  (validadores: migraciones sin cambios en la base); importación (`valores`, `cartera`,
  `contexto`, `anexos`, `polizas`, `clientes`, `archivos`); `clientes/unificacion.py`.
- Frontend: `app/src/data/limites.ts` y atributos `maxLength`/`max` en los formularios.
- Contrato: valores fuera de las opciones en gestión y pago de cuota pasan a ser 422 del esquema
  (con el campo en `detalle`), en lugar del 422 del servicio con `campo`.
- Fuera de alcance: límites de la vigencia de la póliza y `notificaciones/procesar` (HU-046).
