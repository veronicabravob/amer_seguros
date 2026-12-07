# Diseño — HU-049 perfil Técnico y nueva matriz

## D1 — Renombrar el valor del rol

`Usuario.Rol.RECEPCION` se reemplaza por `Usuario.Rol.TECNICO = "Técnico"`. El valor guardado es el
texto visible (así lo consume la SPA y el filtro de usuarios), por eso se cambia el valor y no sólo
la etiqueta. Migración `usuarios/0006_rol_tecnico`: `AlterField` de las opciones y `RunPython` que
pasa `Recepción → Técnico` (reversa `Técnico → Recepción`). La matriz sigue fallando cerrada: si
quedara una cuenta con «Recepción», no tiene acciones.

## D2 — Matriz

Ver la tabla de `docs/hu/HU-049-perfil-tecnico.md`. `polizas.editar` es `Todas` para Cobros y
Técnico (no hay «sus pólizas» para ellos). `dashboard.ver` del asesor sigue `Propias`.

`configuracion.ver` se declara en la matriz (Administrador, Cobros, Técnico) y una prueba unitaria
verifica que coincide con «tiene alguna de las acciones de las tarjetas de Configuración»
(`ACCIONES_CONFIGURACION`), para que no se desincronicen.

## D3 — Tipos de afiliación con acciones propias

Los cuatro catálogos simples comparten `parametros.*`. AMER dio al Técnico coberturas, motivos y
estados de siniestro, no los tipos de afiliación (están en el grupo «Organización»). Se agregan
`afiliacion.ver` (todos: el formulario de clientes los usa) y `afiliacion.gestionar`
(Administrador), y el sub-router `tipos-afiliacion` usa ese prefijo (`Catalogo.permiso`).

## D4 — Panel y rutas de Configuración

Cada tarjeta declara su acción (`accion`) y el panel filtra con `usePuede`; un grupo sin tarjetas no
se pinta. Las rutas hijas de `/configuracion` se envuelven en `RutaConPermiso accion=…` con la misma
acción (listados con `.ver` donde existe pantalla de consulta: usuarios y vendedores; alta con
`.gestionar`). Las tarjetas de Comunicaciones (sin pantalla todavía) se atan a `usuarios.gestionar`:
son de la administración de la agencia.

## D5 — Comisiones en formularios de configuración

Opción elegida: **ocultar y conservar** (la más segura y la que ya aplicaba el API de ramos, que
entrega `pct`/`gastos_defecto` en `null` sin `comisiones.ver`).

- Ramos: `ComisionIn.pct` pasa a opcional. En `catalogos.services`, si quien guarda no tiene
  `comisiones.ver`, se ignoran `pct` y `gastos_defecto` recibidos: para una aseguradora que el ramo
  ya tenía se conservan los valores guardados; para una nueva, 0. Con `comisiones.ver` el `pct` sigue
  siendo obligatorio (422 si falta). El formulario oculta las columnas «% comisión» y «Gastos».
- Vendedores: `pct_comision`, `base_comision`, `comisiones_por_anio` y `comisiones_anuales` salen en
  `null` en `VendedorOut` sin `comisiones.ver`; `VendedorIn.pct_comision` pasa a opcional. Sin
  `comisiones.ver` el servicio ignora esos campos (conserva al editar; al crear: 0 %, prima neta, sin
  porcentajes por año). Con `comisiones.ver`, `pct_comision` sigue obligatorio. El formulario oculta
  la sección del esquema de comisión (no IVA ni retenciones, que son impuestos del vendedor) y el
  listado oculta las columnas de comisión y base.

## D6 — Vendedores asignables

`vendedores.asignables` filtraba por `rol != Administrador`. Ahora usa el alcance de
`polizas.editar`: `Todas` → todos los activos; si no, sólo el enlazado a la cuenta. Sin esto Cobros y
el Técnico no podrían emitir (no tienen vendedor propio).

## D7 — Pruebas E2E

La semilla gana una cuenta Técnico activa ficticia (`sofia.tellez@amerseguros.com`, sede Tunja) para
las pruebas que antes operaban con el asesor (crear/editar clientes y pólizas, anexos, archivos,
siniestros); `paula.ruiz` sigue siendo la cuenta inactiva (ahora Técnico).
