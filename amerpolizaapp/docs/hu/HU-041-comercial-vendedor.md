# HU-041 — La cuenta del comercial queda enlazada a un vendedor

|  |  |
|---|---|
| **Épica** | E11 — Ajustes pedidos por AMER (30-nov) |
| **Prioridad** | Must (bloqueante: los comerciales no pueden emitir pólizas) |
| **Depende de** | HU-017 (vendedores), HU-019 (usuarios), HU-014 (asistente de emisión) |
| **Tipo** | Corrección funcional + herramienta para las cuentas ya creadas |

## Historia

**Como** Administrador de la agencia
**quiero** que al crear la cuenta de un comercial quede enlazada a su vendedor
**para** que el comercial pueda emitir pólizas desde el primer día, sin pasos escondidos.

## Contexto

Pedido de AMER (audio): «creé los usuarios como comerciales, pero cuando van a poner el vendedor no
les deja asignar un vendedor». El vendedor es un registro aparte, enlazado de forma opcional a una
cuenta; el Asesor comercial sólo puede asignar el vendedor enlazado a su cuenta y la emisión exige
vendedor. Las cuentas nuevas no tenían vendedor y no había en la interfaz dónde enlazarlo, así que
el asistente mostraba «Sin vendedor enlazado a tu cuenta» y no dejaba emitir.

Decisión de la usuaria (30-nov): crear la cuenta de un comercial **crea su vendedor
automáticamente**, en la misma operación. (Se descartó una primera versión en que el enlace era
opcional.)

## Criterios de aceptación

### CA-1 — Crear la cuenta del comercial crea su vendedor
**CUANDO** el Administrador crea una cuenta «Asesor comercial» con su tipo y número de documento (obligatorios)
**ENTONCES** queda enlazada a un vendedor nuevo, activo, persona natural, con el nombre, correo, celular y sede de la cuenta y comisión 0 %; el listado avisa «Se creó el vendedor …; completa su comisión en Configuración › Vendedores» con enlace a su ficha, y el comercial ya puede asignarse su vendedor al emitir.

### CA-2 — Sin duplicar
**CUANDO** ya existe un vendedor activo sin cuenta con ese documento
**ENTONCES** la cuenta se enlaza a ese vendedor y no se crea otro (conserva su comisión).

### CA-3 — Vendedor de otra cuenta
**CUANDO** el vendedor de ese documento ya está enlazado a otra cuenta (o está inactivo)
**ENTONCES** el formulario muestra el error en el campo del documento y no se guarda nada.

### CA-4 — Cambiar el perfil a Asesor comercial
**CUANDO** se cambia a «Asesor comercial» el perfil de una cuenta sin vendedor
**ENTONCES** el formulario pide el documento y, al guardar, la cuenta queda con su vendedor como en CA-1/CA-2. Al editar un comercial con vendedor, el formulario muestra el vendedor enlazado con enlace a su ficha y «Cambiar vendedor» permite enlazar el de otro documento.

### CA-5 — Comerciales sin vendedor
**CUANDO** un Asesor comercial no tiene vendedor activo
**ENTONCES** el listado de usuarios lo marca «Sin vendedor» (o «Vendedor inactivo»); la etiqueta lleva al formulario para completar el documento.

### CA-6 — Cuenta en el listado de vendedores
**CUANDO** se abre Configuración › Vendedores
**ENTONCES** cada vendedor muestra su cuenta enlazada o «Sin cuenta».

### CA-7 — Asistente sin vendedor
**CUANDO** un comercial sin vendedor llega al paso 4 del asistente
**ENTONCES** ve «Tu cuenta no está enlazada a un vendedor. Pide al Administrador que la enlace en Configuración › Usuarios.» en vez de un selector vacío (el Administrador sin vendedores activos ve que debe crearlos en Configuración › Vendedores).

### CA-8 — Comerciales que ya existían
**CUANDO** se corre `python manage.py enlazar_vendedores` (simulación) o con `--aplicar`
**ENTONCES** cada comercial sin vendedor se enlaza al vendedor activo sin cuenta con su mismo correo o, si no, su mismo nombre (sin mayúsculas ni acentos), sólo si la coincidencia es única en ambos sentidos; los demás se listan como pendientes con el motivo, para completarlos con CA-5.

## Reglas

- **RN-1** La cuenta del comercial y su vendedor se guardan en la misma transacción: un error no deja una sin el otro.
- **RN-2** Lo que cambia en la cuenta (nombre, correo, celular, sede) pasa a su vendedor si es persona natural; lo que no cambia no pisa los datos del vendedor.
- **RN-3** Desactivar la cuenta o cambiarle el perfil **no** desactiva ni desenlaza su vendedor (sus pólizas y comisiones siguen igual); desactivar al vendedor es una decisión aparte en Configuración › Vendedores.
- **RN-4** Sólo el Administrador gestiona cuentas. El Asesor sigue asignando sólo su propio vendedor.

## Notas de diseño

Ver `openspec/changes/archive/2026-11-30-hu-041-comercial-vendedor/design.md` (D1–D8). Lógica en
`api/apps/comisiones/vendedores.py` (`asegurar_vendedor`, `sincronizar_con_cuenta`) y
`api/apps/comisiones/enlace_cuentas.py`; llamada desde `api/apps/usuarios/gestion.py`.

## Uso en producción (una vez)

```bash
cd api
uv run python manage.py enlazar_vendedores            # simula y lista
uv run python manage.py enlazar_vendedores --aplicar  # enlaza las coincidencias únicas
```

Las cuentas que queden pendientes aparecen con «Sin vendedor» en Configuración › Usuarios.

## Preguntas abiertas para AMER

1. ¿Los vendedores que ya existen tienen el mismo correo que la cuenta del comercial? Si no, el
   comando sólo podrá enlazar por nombre exacto y el resto se completa a mano con la cédula.
2. Cuando un comercial se retira: ¿basta con desactivar la cuenta (su vendedor sigue activo para
   las renovaciones) o también desean desactivar el vendedor automáticamente?
3. ¿Un comercial puede ser agencia (persona jurídica con NIT)? Hoy la cuenta sólo crea vendedores
   persona natural; una agencia se crea en Configuración › Vendedores.
4. ¿Qué porcentaje de comisión por omisión quieren para los vendedores nuevos? Hoy queda en 0 % y
   se avisa completarlo.
