# Diseño — HU-041 cuenta del comercial enlazada a un vendedor

## Contexto

`Vendedor.usuario` es un OneToOne opcional (HU-017 D1). `asignables` deja al no-Administrador
sólo el vendedor activo enlazado a su cuenta y la emisión exige vendedor. No había interfaz para
enlazar. La usuaria decidió (30-nov) que crear la cuenta de un comercial cree su vendedor
automáticamente, en la misma operación. Una primera versión con enlace opcional (enlazar /
crear / dejar para después) se reemplazó por esta antes de integrarse.

## D1 — El vendedor se resuelve por documento, en la misma petición

`POST`/`PUT /api/usuarios` reciben `vendedor_tipo_documento` y `vendedor_documento` (campos
planos para que el error llegue con su propia clave y la pantalla lo ponga en el campo correcto).
`apps/comisiones/vendedores.asegurar_vendedor` se llama dentro de la transacción que guarda la
cuenta, así que un error deshace todo (ni cuenta ni vendedor a medias). Por documento (comparado
sólo por letras y dígitos, como en HU-017):

- existe, activo y sin cuenta → se **enlaza** (no se duplica);
- existe con otra cuenta → `409 vendedor_con_otra_cuenta` en `vendedor_documento`;
- existe inactivo → `409 vendedor_inactivo` (que el Administrador decida si lo reactiva);
- no existe → se **crea**.

La cuenta no tiene documento propio: el documento vive en el vendedor.

## D2 — Vendedor creado con los datos de la cuenta

Nombre, correo, celular y sede de la cuenta; persona **natural** (el tipo de documento se limita a
C.C., C.E. y pasaporte; NIT se rechaza con el mensaje del vendedor); activo; comisión **0 %** con
los demás valores por omisión del vendedor (base prima neta, IVA 19 %, sin retenciones). Así se
puede emitir de inmediato; la comisión se completa en Configuración › Vendedores y el listado de
usuarios lo avisa con un enlace a la ficha (la respuesta trae `vendedor_creado`).

## D3 — Cuándo se exige

- Al **crear** con perfil «Asesor comercial»: documento obligatorio.
- Al **editar** una cuenta que termina como «Asesor comercial» **sin** vendedor (p. ej. al cambiarle
  el perfil, o un comercial antiguo): obligatorio.
- Al editar un comercial **con** vendedor: opcional; si se escribe un documento distinto
  («Cambiar vendedor») se resuelve como en D1 y el anterior queda desenlazado (activo, con sus
  pólizas). El mismo documento no cambia nada.
- Otros perfiles: no se crea vendedor y el documento se ignora.

## D4 — Sincronizar la cuenta con su vendedor

Al editar la cuenta, cada dato que **cambió** (nombre, correo, celular, sede) se copia al vendedor
enlazado, si es persona natural, y queda en su bitácora. Lo que no cambia en la cuenta no pisa al
vendedor: un vendedor que ya existía con otro nombre (enlazado por documento) lo conserva hasta
que se edite el nombre de la cuenta. Un vendedor persona jurídica (una agencia) no se toca. Se
eligió sincronizar porque para un comercial la cuenta y el vendedor son la misma persona y así los
datos se mantienen en un solo lugar; editar el vendedor directamente sigue siendo posible.

## D5 — Desactivar la cuenta o cambiarle el perfil

El vendedor **queda activo y enlazado**: tiene pólizas, comisiones y renovaciones que no deben
romperse, y el Administrador puede seguir asignándolo. Si el comercial se va, el Administrador
desactiva el vendedor en Configuración › Vendedores (decisión aparte). Cambiar el perfil a otro
tampoco lo desenlaza.

## D6 — Comerciales que ya existían

`manage.py enlazar_vendedores` (simulación por omisión, `--aplicar`, `--usuario`): para cada
«Asesor comercial» sin vendedor busca entre los vendedores activos sin cuenta uno con su correo y,
si no, con su nombre normalizado. Enlaza sólo si la coincidencia es única y el vendedor no coincide
con otra cuenta; lo demás lo lista como pendiente con el motivo. No hay coincidencia por documento
porque la cuenta no lo tiene. Los pendientes se completan desde el listado de usuarios: la etiqueta
«Sin vendedor» lleva al formulario, que pide el documento (D3).

## D7 — Avisos en los listados

`UsuarioGestionOut` trae `vendedor_id`, `vendedor`, `vendedor_activo`, `sin_vendedor` (Asesor
comercial sin vendedor activo, es decir, que no puede emitir) y `vendedor_creado`. Se usa
`select_related("vendedor")` para no hacer una consulta por fila. El listado de vendedores muestra
la columna «Cuenta» (el dato `usuario` ya venía en el API) y el API acepta `sin_cuenta`.

## D8 — Asistente sin vendedor

Si la lista de asignables llega vacía, el paso 4 muestra un aviso en vez del selector: al Asesor,
«Tu cuenta no está enlazada a un vendedor. Pide al Administrador que la enlace en Configuración ›
Usuarios.»; al Administrador (quien tiene `vendedores.gestionar`), que no hay vendedores activos.
Un Asesor con su vendedor inactivo ve el mismo aviso. Sólo se toca ese bloque del archivo (HU-044
edita el resto en paralelo).

## Riesgos

- Un formulario de vendedor abierto antes de enlazar la cuenta reenvía el `usuario_id` viejo al
  guardarse y podría deshacer el enlace (carrera entre dos pestañas del Administrador). Se acepta.
- Integraciones que creen «Asesor comercial» por el API sin documento ahora reciben `422`.
