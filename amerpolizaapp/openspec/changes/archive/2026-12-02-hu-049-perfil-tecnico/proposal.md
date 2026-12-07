# HU-049 — Perfil Técnico y nueva matriz de permisos

## Why

AMER envió el 02-dic la hoja «Perfiles y permisos AMER» y un documento de comentarios. Definen el
«perfil técnico» que HU-045 dejó pendiente (en la columna que era Recepción), dejan al asesor
comercial sólo en consulta y amplían Cobros. El Técnico, además, mantiene los catálogos de pólizas y
crea vendedores desde Configuración.

## What Changes

- **BREAKING** El perfil Recepción pasa a llamarse **Técnico** (valor del campo `rol`, etiqueta,
  semilla, filtro de usuarios); migración de datos de las cuentas existentes.
- Nueva matriz (`api/apps/usuarios/permisos.py`): el asesor pierde crear/editar clientes y pólizas;
  Cobros gana clientes, pólizas (Todas), cancelar, anular recibos y vendedores; el Técnico gana
  editar clientes, pólizas (Todas), cancelar, avisos, registrar pagos, vendedores y la gestión de
  aseguradoras, ramos y parámetros. Acciones nuevas `afiliacion.ver`/`afiliacion.gestionar` para
  separar los tipos de afiliación de los catálogos de pólizas.
- `configuracion.ver` para Administrador, Cobros y Técnico; el panel de Configuración muestra sólo
  las tarjetas que el perfil puede usar y cada ruta hija se protege con su acción.
- Ramos y vendedores: sin `comisiones.ver` el formulario no muestra comisiones y el backend las
  conserva al guardar (0 en registros nuevos).
- Vendedores asignables en la emisión: todos los activos para quien tiene `polizas.editar` Todas.

## Capabilities

### New Capabilities

(ninguna)

### Modified Capabilities

- `control-acceso`: alcances de Asesor, Cobros y Técnico (antes Recepción); caja, avisos,
  cancelación, comisiones en formularios de configuración y panel de Configuración por tarjetas.
- `usuarios`: lista de perfiles.
- `clientes`: quién crea, edita y cambia el estado.
- `polizas`: quién edita y renueva.
- `archivos-cliente`: quién carga y elimina.
- `bitacora-cobro`: quién registra.
- `vendedores`: quién gestiona y comisiones ocultas sin `comisiones.ver`.
- `ramos`: quién gestiona y comisiones ocultas sin `comisiones.ver`.
- `emision-polizas`: vendedores asignables por alcance.

## Impact

- API: `usuarios` (modelo, migración `0006_rol_tecnico`, matriz, semilla), `parametros/api.py`
  (permiso de tipos de afiliación), `catalogos/services.py` (conservar comisiones), `comisiones`
  (esquemas y servicio de vendedores, asignables).
- SPA: `api/usuarios.ts` (perfiles), `api/sesion.ts` (acciones), `App.tsx` (guardas por tarjeta),
  `ConfigPanelPage.tsx`, `RamoFormPage.tsx`, `VendedorFormPage.tsx`, `VendedoresListPage.tsx`.
- Pruebas: pytest, Vitest y E2E que suponían que el asesor crea o edita; E2E nuevo de HU-049.
- Docs: HU-020, HU-045, HU-049, DATOS.md, briefs.
