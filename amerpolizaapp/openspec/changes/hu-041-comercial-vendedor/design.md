# Diseño — HU-041 cuenta del comercial enlazada a un vendedor

## Contexto

`Vendedor.usuario` es un OneToOne opcional (HU-017 D1). `asignables` deja al no-Administrador
sólo el vendedor activo enlazado a su cuenta y la emisión exige vendedor. No había interfaz para
enlazar: el formulario del vendedor sólo mostraba la cuenta enlazada.

## D1 — El enlace se hace desde la cuenta, en la misma petición

Se agregan a `POST /api/usuarios` y `PUT /api/usuarios/{id}` campos planos opcionales:
`vendedor_accion` (`enlazar` | `crear` | `quitar`), `vendedor_id`, `vendedor_tipo_documento` y
`vendedor_documento`. Sin `vendedor_accion` (o vacío) el enlace no cambia, así que los clientes
actuales siguen igual. Se eligió la misma petición y no un endpoint aparte para que crear la
cuenta y su vendedor sea **atómico**: si el documento del vendedor está repetido, tampoco se crea
la cuenta, y el Administrador corrige y reintenta sin dejar cuentas a medias. Los campos son
planos (no un objeto anidado) para que los errores lleguen con una clave propia
(`vendedor_documento`, no `documento`) que la pantalla pone junto al campo correcto.

La lógica vive en `apps/comisiones/vendedores.py` (`enlazar_cuenta`), que reutiliza las
validaciones del vendedor (documento por tipo de persona, documento único) y reetiqueta sus
errores con el prefijo `vendedor_`. `apps/usuarios/gestion.py` la llama después de guardar la
cuenta, dentro de su transacción.

## D2 — Crear el vendedor con los datos de la cuenta

Nombre, sede, correo y celular salen de la cuenta; se piden tipo y número de documento (el
vendedor exige documento único). Es persona **natural** (un comercial es una persona; NIT queda
fuera de las opciones y el API lo rechaza con el mensaje del vendedor). El esquema de comisión
queda en **0 %** con los valores por omisión del vendedor (base prima neta, IVA 19 %, sin
retenciones): la póliza se puede emitir y la comisión se completa en Configuración › Vendedores;
la pantalla lo avisa. Después de crearlo, el vendedor es independiente: cambiar el nombre o la
sede de la cuenta no cambia los del vendedor.

## D3 — Enlazar un vendedor existente

Sólo vendedores **activos** sin cuenta (o el ya enlazado a esta misma cuenta). Se bloquea la fila
del vendedor (`select_for_update`) para que dos administradores no lo enlacen a dos cuentas a la
vez; el OneToOne de la base es la última barrera. El selector de la pantalla se llena con
`GET /api/vendedores?activo=true&sin_cuenta=true` (permiso `vendedores.ver`, que tiene el
Administrador, el único que gestiona cuentas).

## D4 — Uno a uno, el nuevo reemplaza al anterior; quitar

Una cuenta tiene a lo sumo un vendedor. Enlazar o crear otro **desenlaza** el anterior (que queda
como vendedor sin cuenta, con sus pólizas intactas). `quitar` deja la cuenta sin vendedor. Cada
cambio de enlace queda en la bitácora del vendedor y el resumen de la edición de la cuenta.

## D5 — Para qué perfiles

El API acepta el enlace para cualquier perfil (un Administrador que también vende puede tener su
vendedor, y `asignables` ya lo pone primero). La pantalla muestra la sección cuando el perfil es
«Asesor comercial» o cuando la cuenta ya tiene un vendedor enlazado (para verlo o quitarlo). Al
crear un Asesor comercial la opción por omisión es «Crear vendedor con los datos de la cuenta»,
porque el problema de AMER es justamente que nadie descubría el enlace; «Dejar sin vendedor por
ahora» sigue disponible (p. ej. si aún no tienen la cédula). No se cambia el enlace al cambiar de
perfil.

## D6 — Avisos en los listados

`UsuarioGestionOut` trae `vendedor_id`, `vendedor`, `vendedor_activo` y `sin_vendedor`
(Asesor comercial sin vendedor activo enlazado, es decir, que no puede emitir). El listado de
usuarios muestra «Sin vendedor» o «Vendedor inactivo»; el listado de vendedores, la columna
«Cuenta» (el dato `usuario` ya venía en el API). Se usa `select_related("vendedor")` para no hacer
una consulta por fila.

## D7 — Asistente sin vendedor

Si la lista de asignables llega vacía, el paso 4 muestra un aviso en vez del selector: al Asesor,
«Tu cuenta no está enlazada a un vendedor. Pide al Administrador que la enlace en Configuración ›
Usuarios.»; al Administrador (quien tiene `vendedores.gestionar`), que no hay vendedores activos y
se crean en Configuración › Vendedores. Un Asesor con su vendedor inactivo ve el mismo aviso (para
él la causa práctica es la misma: el Administrador debe revisarlo). Sólo se toca ese bloque del
archivo (otro cambio en curso, HU-044, edita el resto).

## Riesgos

- Un formulario de vendedor abierto antes de enlazar la cuenta reenvía `usuario_id` viejo al
  guardarse y podría deshacer el enlace. Es una carrera entre dos pestañas del Administrador; se
  acepta y se documenta.
