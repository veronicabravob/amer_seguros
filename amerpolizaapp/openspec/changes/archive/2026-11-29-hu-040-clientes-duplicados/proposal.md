# HU-040 — Clientes duplicados en la importación y unificación de clientes

## Why

Tras la migración del sistema anterior hay clientes repetidos. El importador de pólizas buscaba al
tomador sólo por documento: si el cliente del listado no tenía documento (o el origen puso el
teléfono en la columna del documento, o lo escribió con dos dígitos intercambiados), creaba otro
cliente desde la póliza, con el nombre tal cual lo traía el origen (p. ej. con un «- » delante).
Tampoco había forma segura de unir dos registros del mismo cliente ni de avisar al crear uno que
ya existe sin documento o con otro tipo de documento. La meta es no tener clientes repetidos.

## What Changes

- **Nombres limpios**: la importación quita la puntuación sobrante al inicio y al final de los
  nombres («- », «. », «* », guiones sueltos); el punto de una sigla se respeta.
- **Importación sin duplicados** (`apps/importacion/clientes.py`):
  - El tomador (o asegurado) cuyo documento no está se reconoce por su nombre limpio cuando es el
    de un único cliente persona y (a) ese cliente no tiene documento —se completa sólo si todas
    las pólizas dan el mismo; si no, queda vacío y se reporta—, (b) el documento no es una cédula
    plausible (p. ej. el teléfono) o (c) los documentos difieren en un dígito o dos vecinos
    intercambiados. Si la fila no trae la cédula del cliente, también cuenta el nombre del cliente.
  - En el listado, la fila del mismo cliente que el único otro de igual nombre se une a él: sin
    documento, con el teléfono como documento, con el NIT escrito en el nombre o con el NIT mal
    escrito.
  - Nunca por nombre: empresas o NIT en pólizas, ni dos personas con documentos válidos distintos.
    Cada reconocimiento queda como aviso en el reporte.
  - Una fila que ya se unificó con otro cliente sólo completa datos vacíos: una nueva importación
    no recrea el duplicado ni le cambia el documento, el tipo o el nombre.
- **Comando `unificar_clientes`** (`apps/clientes`): `--conservar <id> --absorber <id>...
  [--documento] [--tipo-documento] [--aplicar] [--usuario]`, simulación por omisión, una
  transacción, seguro de repetir. Mueve toda relación a `Cliente` y la procedencia de la
  importación, completa campos vacíos, guarda lo distinto en observaciones, deja bitácora y borra
  los absorbidos. `--sugerir` lista (sólo lectura) los posibles duplicados: claros, ambiguos y
  homónimos.
- **Aviso al crear un cliente**: `GET /api/clientes/posibles-duplicados` y un aviso en el
  formulario de alta con los clientes de igual nombre, teléfono, correo o número de documento
  (también con otro tipo), con enlace a su ficha. No impide crear el cliente.

## Capabilities

### New Capabilities

_(ninguna)_

### Modified Capabilities

- `clientes`: requisitos nuevos de aviso de posibles duplicados y de unificación de clientes, y de
  importación sin clientes duplicados.

## Impact

- `api/apps/clientes`: `duplicados.py` (reglas puras), `unificacion.py`, `sugerencias.py`,
  comando `unificar_clientes`, servicio y endpoint `posibles-duplicados`.
- `api/apps/importacion/clientes.py`: limpieza de nombres, índice por nombre, reconocimiento por
  nombre y unión en el listado.
- `app/src/pages/clientes/ClienteFormPage.tsx` y `app/src/api/clientes.ts`: aviso en el alta.
- Sin migraciones.
