# HU-043 — Representante legal de la empresa

## Why

AMER pidió el 30-nov: «En la opción de crear empresa, validar si se puede dejar la información del
representante legal: nombre, cédula, fecha de nacimiento». Hoy un cliente Empresa o Consorcio sólo
guarda la razón social y el NIT: el representante, que firma las solicitudes y a quien se le piden
documentos y se llama para renovar, queda en las observaciones o en la cabeza del asesor.

## What Changes

- **Datos del representante legal** en el cliente Empresa y Consorcio, todos opcionales: nombre
  completo, tipo de documento (C.C. por omisión, C.E. o pasaporte), número de documento y fecha de
  nacimiento. Migración nueva `clientes/0004`.
- **Validaciones** coherentes con las de persona: formato del documento por tipo (las mismas reglas
  del documento del cliente, sin NIT), fecha de nacimiento no futura y representante mayor de edad
  (18 años), y el nombre obligatorio si se escribió su documento o su fecha (un borrador no lo
  exige). El documento del representante no es único: una persona puede representar a varias
  empresas.
- **Alta y edición**: sección «Representante legal» en el formulario de Empresa y Consorcio (no
  aparece para Persona), también al retomar un borrador.
- **Ficha**: bloque «Representante legal» en la ficha de Empresa y Consorcio.
- **Bitácora**: los cambios de estos campos quedan en la actividad del cliente como los demás.
- **Búsqueda**: el listado de clientes (y la búsqueda superior estando en Clientes) también
  encuentra la empresa por el número de documento de su representante.
- **Persona**: nunca guarda representante; el servicio lo deja vacío. Al unificar clientes, un
  cliente persona no recibe el representante de otro registro: queda en sus observaciones.

## Capabilities

### New Capabilities

_(ninguna)_

### Modified Capabilities

- `clientes`: requisito nuevo de representante legal (alta, edición, ficha, bitácora y búsqueda) y
  la búsqueda del listado también por el documento del representante.

## Impact

- `api/apps/clientes`: `models.py` (campos y normalización), migración `0004`, `schemas.py`,
  `services.py` (validación, limpieza para persona, búsqueda), `unificacion.py`.
- `app/src/api/clientes.ts`, `app/src/pages/clientes/ClienteFormPage.tsx` y
  `ClienteDetailPage.tsx`.
- E2E nueva `e2e/specs/hu-043-representante-legal.spec.ts`.
- Sin cambios en el asistente de pólizas, la importación ni la exportación.
