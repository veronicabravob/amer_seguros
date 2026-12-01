# HU-041 — La cuenta del comercial queda enlazada a un vendedor

## Why

AMER creó las cuentas de sus comerciales con el perfil «Asesor comercial», pero al emitir una
póliza el asistente no les deja asignar vendedor («Sin vendedor enlazado a tu cuenta») y no pueden
emitir. El vendedor es un registro aparte con una cuenta enlazada opcional; el Asesor sólo puede
asignar el vendedor enlazado a su cuenta y la emisión exige vendedor. Una cuenta nueva no tiene
vendedor enlazado y hoy no hay en la interfaz un lugar donde enlazarlo: el formulario del vendedor
sólo muestra la cuenta, no la deja elegir.

## What Changes

- **Formulario de usuario** (Configuración › Usuarios): con el perfil «Asesor comercial», una
  sección «Vendedor» para enlazar un vendedor activo sin cuenta, crear el vendedor con los datos
  de la cuenta (nombre, sede, correo y celular; pide tipo y número de documento; esquema de
  comisión en 0 % para completar después en Configuración › Vendedores) o dejarlo para después.
  Funciona al crear y al editar; al editar muestra el vendedor enlazado con enlace a su ficha y
  permite cambiarlo o quitarlo.
- **API de usuarios**: `POST /api/usuarios` y `PUT /api/usuarios/{id}` aceptan
  `vendedor_accion` (`enlazar`, `crear`, `quitar`) con `vendedor_id` o
  `vendedor_tipo_documento` + `vendedor_documento`, en la misma transacción que la cuenta.
  Las respuestas traen el vendedor enlazado (`vendedor_id`, `vendedor`, `vendedor_activo`) y
  `sin_vendedor`. Sin `vendedor_accion` nada cambia (compatible con lo existente).
- **API de vendedores**: `GET /api/vendedores?sin_cuenta=true` lista los vendedores sin cuenta.
- **Listado de usuarios**: etiqueta «Sin vendedor» (o «Vendedor inactivo») en los Asesores
  comerciales que no pueden emitir.
- **Listado de vendedores**: columna «Cuenta» con la cuenta enlazada o «Sin cuenta».
- **Asistente de póliza** (paso 4): si la cuenta no tiene vendedor que asignar, un mensaje claro
  en vez de un selector vacío.
- Sólo el Administrador enlaza (permisos `usuarios.gestionar` existentes). La regla de que el
  Asesor sólo asigna su propio vendedor no cambia.

## Capabilities

### New Capabilities

_(ninguna)_

### Modified Capabilities

- `usuarios`: enlace de la cuenta del Asesor comercial a un vendedor desde el formulario de la
  cuenta y aviso de comerciales sin vendedor en el listado.
- `vendedores`: indicación de la cuenta enlazada en el listado.
- `emision-polizas`: mensaje cuando la cuenta no tiene vendedor que asignar.

## Impact

- `api/apps/comisiones/vendedores.py` (enlazar, crear para la cuenta, quitar, filtro sin cuenta),
  `api/apps/comisiones/api.py`.
- `api/apps/usuarios/gestion.py`, `schemas.py`.
- `app/src/api/usuarios.ts`, `app/src/api/vendedores.ts`,
  `app/src/pages/config/UsuarioFormPage.tsx`, `UsuariosListPage.tsx`, `VendedoresListPage.tsx`,
  `app/src/pages/polizas/PolizaCreatePage.tsx` (sólo el bloque del vendedor del paso 4).
- Sin migraciones: el enlace ya existe (`Vendedor.usuario`, OneToOne opcional).
