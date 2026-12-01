# HU-041 — La cuenta del comercial queda enlazada a un vendedor

## Why

AMER creó las cuentas de sus comerciales con el perfil «Asesor comercial», pero al emitir una
póliza el asistente no les deja asignar vendedor («Sin vendedor enlazado a tu cuenta») y no pueden
emitir. El vendedor es un registro aparte con una cuenta enlazada opcional; el Asesor sólo puede
asignar el vendedor enlazado a su cuenta y la emisión exige vendedor. Una cuenta nueva no tenía
vendedor y en la interfaz no había dónde enlazarlo: el formulario del vendedor sólo mostraba la
cuenta. Decisión de la usuaria (30-nov): crear la cuenta de un comercial **debe** dejarlo con su
vendedor, en la misma operación, sin pasos aparte.

## What Changes

- **Formulario de usuario**: con el perfil «Asesor comercial» pide tipo y número de documento
  (obligatorios si la cuenta no tiene vendedor). Al guardar, el API enlaza el vendedor activo sin
  cuenta de ese documento o crea uno con los datos de la cuenta (nombre, correo, celular, sede),
  persona natural, comisión en 0 %. El listado avisa «Se creó el vendedor; completa su comisión en
  Configuración › Vendedores» con enlace a su ficha. Al editar muestra el vendedor enlazado (con
  enlace) y permite cambiarlo por el de otro documento. Igual al cambiar el perfil a comercial.
- **Sincronización**: lo que cambia en la cuenta (nombre, correo, celular, sede) pasa a su vendedor
  persona natural. Desactivar la cuenta o cambiarle el perfil no toca el vendedor.
- **API de usuarios**: `POST`/`PUT /api/usuarios` aceptan `vendedor_tipo_documento` y
  `vendedor_documento`; las respuestas traen `vendedor_id`, `vendedor`, `vendedor_activo`,
  `sin_vendedor` y `vendedor_creado`.
- **API de vendedores**: `GET /api/vendedores?sin_cuenta=true|false`.
- **Comando** `manage.py enlazar_vendedores [--aplicar]` para los comerciales que ya existían sin
  vendedor: enlaza por correo o nombre con coincidencia única y lista los pendientes.
- **Listado de usuarios**: etiqueta «Sin vendedor» / «Vendedor inactivo» que lleva al formulario
  para completar el documento.
- **Listado de vendedores**: columna «Cuenta».
- **Asistente de póliza** (paso 4): si no hay vendedor que asignar, un mensaje claro en vez de un
  selector vacío.
- La regla de que el Asesor sólo asigna su propio vendedor no cambia; sólo el Administrador
  gestiona cuentas.

## Capabilities

### New Capabilities

_(ninguna)_

### Modified Capabilities

- `usuarios`: vendedor automático del comercial, sincronización con su vendedor, aviso de
  comerciales sin vendedor y comando de enlace de los existentes.
- `vendedores`: cuenta enlazada en el listado.
- `emision-polizas`: mensaje cuando la cuenta no tiene vendedor que asignar.

## Impact

- `api/apps/comisiones/vendedores.py` (`asegurar_vendedor`, `sincronizar_con_cuenta`, filtro
  `sin_cuenta`), `enlace_cuentas.py`, comando `enlazar_vendedores`, `api.py`.
- `api/apps/usuarios/gestion.py`, `schemas.py`.
- `app/src/api/usuarios.ts`, `app/src/pages/config/UsuarioFormPage.tsx`, `UsuariosListPage.tsx`,
  `VendedoresListPage.tsx`, `app/src/pages/polizas/PolizaCreatePage.tsx` (sólo el bloque del
  vendedor del paso 4).
- Sin migraciones: el enlace ya existe (`Vendedor.usuario`, OneToOne opcional).
- Compatibilidad: crear o editar (sin vendedor) un «Asesor comercial» por el API ahora exige
  `vendedor_documento`.
