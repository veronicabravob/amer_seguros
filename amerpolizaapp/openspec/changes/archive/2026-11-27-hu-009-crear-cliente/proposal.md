# HU-009 — Crear cliente

## Why

Sin alta de clientes no hay emisión de pólizas. `app/src/pages/clientes/ClienteFormPage.tsx` ya
tiene el formulario por bloques y el listado ya abre el modal de tipo, pero el botón "Crear
cliente" sólo vuelve al listado: nada se valida ni se guarda. Este cambio define qué es
obligatorio según el tipo de cliente, cómo se valida el documento, cómo nace el estado del
cliente, cómo se registra la autorización de tratamiento de datos (que después condiciona las
notificaciones automáticas de HU-026) y cómo se guarda y se retoma un borrador.

## What Changes

- **Modelo `Cliente` ampliado** con los datos del formulario: fecha de nacimiento, género,
  estado civil, país, departamento, perfil comercial y patrimonial (categoría, referido, ingreso
  mensual y patrimonio en `Decimal` no negativo, casa propia, hijos, vehículo, observaciones),
  autorización de tratamiento de datos (marca, fecha y usuario), cinco preferencias de
  notificación y la marca `es_borrador`.
- **Validación del documento por tipo**: C.C. sólo dígitos (se presenta con puntos), C.E. y
  Pasaporte alfanuméricos, NIT con dígito de verificación (`apps.catalogos.nit`). Único por
  agencia y tipo de documento.
- **Endpoints** `POST /api/clientes` (alta o borrador), `GET /api/clientes/validar-documento`,
  `GET /api/clientes/borradores`, `GET|PUT|DELETE /api/clientes/borradores/{id}`.
- **Punto de extensión de RN-2** `marcar_cliente_por_poliza_vigente(usuario, cliente)`: la
  transición Prospecto → Cliente vive en un solo lugar y la llamará la emisión (HU-014).
- **Punto de extensión de RN-3** `puede_notificar(cliente, preferencia)`: sin autorización de
  datos no se notifica, aunque la preferencia esté activa (HU-026).
- **Pantalla** `ClienteFormPage.tsx` conectada al API: campos según el tipo, validación en vivo
  del documento, errores por campo, guardar borrador, retomarlo y confirmación al cancelar con
  cambios. El listado ofrece los borradores pendientes.

## Capabilities

### New Capabilities
<!-- Ninguna. -->

### Modified Capabilities
- `clientes`: alta de clientes (persona, empresa y consorcio), unicidad del documento,
  autorización de datos y borradores.

## Impact

**Código nuevo**
- `api/apps/clientes/migrations/0002_*.py`, `api/apps/clientes/documentos.py`,
  `api/apps/clientes/tests/test_alta.py`, `test_endpoints_alta.py`.
- `app/src/pages/clientes/ClienteFormPage.test.tsx`.
- `e2e/specs/hu-009-crear-cliente.spec.ts`.

**Código modificado**
- `api/apps/clientes/{models,schemas,services,api}.py`.
- `app/src/api/clientes.ts`, `app/src/pages/clientes/ClienteFormPage.tsx`,
  `app/src/pages/clientes/ClientesListPage.tsx` (acceso a borradores).

**No se toca**
- `apps/core/permisos.py`, `apps/usuarios/*` (trabajo paralelo de E2).
