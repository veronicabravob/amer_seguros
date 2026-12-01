# HU-044 — Emisión de póliza: contrato, número único, cliente nuevo y observaciones

## Why

AMER pidió el 30-nov cuatro ajustes al crear pólizas: poder adjuntar el **contrato** como tipo de
documento; que **no se pueda crear otra póliza con un número que ya existe** (para que la gente vaya
a la póliza creada y suba allí los anexos, en lugar de duplicarla); **crear el cliente sin salir
del asistente** cuando aún no está registrado; y un **cuadro de observaciones** en la póliza.
Hoy el número sólo es único dentro de la misma aseguradora, el alta de cliente obliga a abandonar
el asistente y la póliza no tiene dónde guardar notas libres.

## What Changes

- **Contrato**: nuevo tipo de documento de la póliza «Contrato» en la lista fija (Póliza, Tarjeta
  de propiedad, Cédula, Contrato, Otro). Es exigible: una línea (ramo principal) puede marcarlo
  como obligatorio; por omisión ninguna lo exige. El paso 4 del asistente permite adjuntarlo como
  documento adicional aunque la línea no lo exija, la pestaña Archivos lo ofrece y la importación
  de archivos deduce «Contrato» cuando el nombre contiene «contrato».
- **Número de póliza único en toda la agencia** (sin importar la aseguradora): mientras se escribe
  el número, el asistente consulta si ya existe y, si existe, no deja avanzar y muestra «Ya existe
  la póliza Nº X (aseguradora, cliente)» con el enlace «Ir a la póliza para subir los anexos». El
  backend rechaza el número repetido al emitir y al renovar (`409 numero_duplicado`).
  **BREAKING** para el comportamiento anterior (antes se permitía el mismo número en otra
  aseguradora). La restricción de la base sigue siendo por aseguradora (ver design D2).
- **Crear el cliente desde el asistente**: en el paso 1, quien tiene `clientes.crear` ve «Crear
  cliente», que abre un diálogo con los datos mínimos (tipo, tipo y número de documento, nombres y
  apellidos o razón social, teléfono, correo, ciudad) y el aviso de posibles duplicados de HU-040;
  al guardar, el cliente queda elegido como tomador.
- **Observaciones de la póliza**: campo de texto libre opcional en el asistente (paso 2), en el
  resumen antes de guardar, en el detalle de la póliza y editable después por quien puede editar
  la póliza, con registro en el historial.

## Capabilities

### New Capabilities

_(ninguna)_

### Modified Capabilities

- `emision-polizas`: número único en toda la agencia con aviso en vivo y enlace a la póliza
  existente; crear el cliente desde el asistente; observaciones al emitir.
- `polizas`: observaciones en el detalle y su edición posterior.
- `documentos-obligatorios`: el Contrato entra en la lista de documentos exigibles, se puede
  adjuntar como adicional al emitir y se deduce al importar.
- `archivos-poliza`: el tipo de documento Contrato en la carga de archivos.

## Impact

- `api/apps/catalogos/models.py` y `schemas.py`: tipo `contrato`.
- `api/apps/polizas`: `models.py` (campo `observaciones`, migración `0014`), `emision.py` (número
  único global, observaciones), `api.py` (`validar-numero` sin aseguradora, `documento_contrato`
  en el multipart, `PATCH /{id}/observaciones`), `services.py` (detalle y edición),
  `documentos.py` (artículo del contrato).
- `api/apps/importacion/archivos.py`: palabra «contrato».
- `app/src/api/{documentos,emision,polizas}.ts`, `PolizaCreatePage.tsx`,
  `DocumentosObligatorios.tsx`, `PolizaDetailPage.tsx` y un diálogo nuevo de alta rápida de
  cliente. No se toca `ClienteFormPage.tsx` ni `apps/clientes/models.py`.
