# Diseño — HU-045 cancelar una póliza vigente

## D1 — La cancelación vive en la póliza

`Poliza` gana `fecha_cancelacion` (fecha), `motivo_cancelacion` (FK a `parametros.MotivoPoliza`
con `limit_choices_to={"cancelacion": True}`, `PROTECT`), `observacion_cancelacion` (texto),
`cancelada_por` (usuario, `SET_NULL`) y `cancelada_en` (momento del registro). Todos vacíos en las
pólizas no canceladas y en las canceladas que llegaron de la importación (el sistema anterior no
trae esos datos: el detalle lo dice). No se creó un modelo aparte porque la cancelación es única
(no se revierte, D4) y así se lee junto con la póliza sin otra consulta. Migración `0015`.

El motivo usado cuenta como uso del catálogo (`registrar_contador_de_uso`): con cancelaciones no se
elimina, se inactiva (HU-006 RN-3).

## D2 — Reglas (`apps/polizas/cancelacion.py`)

- **Disponibilidad**: sólo `estado = Vigente` y `fecha_fin >= hoy` (en vigor: Vigente o Por
  vencer). La vencida no se cancela: ya no cubre y lo que corresponde es no renovarla. Igual que
  renovación y anexos, `disponibilidad()` devuelve `{disponible, motivo}` para el detalle.
- **Fecha**: por omisión hoy; no futura (la cancelación se registra cuando ocurre) y no anterior
  al inicio de la vigencia. Si la póliza aún no empieza (inicio futuro), el único valor válido es
  hoy. Es una fecha informativa: no recalcula la prima ni genera devolución (pregunta abierta).
- **Motivo**: activo y marcado «Cancelación» (HU-006); si no → `422` en `motivo_id`.
- **Observación**: obligatoria, hasta 1000 caracteres → `422` en `observacion`.
- **Permiso**: `polizas.cancelar`, alcance Todas, sólo Administrador (D3). No se usa
  `polizas.editar` porque cancelar tiene efecto en cartera y comisiones y AMER pidió que lo haga
  quien administra.
- La operación es atómica con `select_for_update` sobre la póliza (dos cancelaciones simultáneas no
  duplican el evento) y deja un evento `cambiar_estado` en la bitácora con
  `cambios.estado = Vigente → Cancelada`, `motivo`, `fecha` y `observacion`, que el historial de
  HU-030 ya presenta como «Cambio de estado».

## D3 — Permiso

`polizas.cancelar: _solo(ADMIN)`. Pregunta abierta para AMER: ¿también el Asesor comercial (sobre
sus pólizas, alcance Propias)? Cambiarlo es una línea de la matriz.

## D4 — Sin reversión

No se ofrece «Reactivar». Una cancelación por error se corrige hoy en la base; si AMER lo pide, la
reversión sería otra HU con su propio permiso y su evento (pregunta abierta). Los datos guardados
(D1) bastan para implementarla después.

## D5 — Efectos

Ya existían y ahora se alcanzan desde la aplicación:

- `cuotas.se_cobra` y los filtros de Por cobrar, avisos de cobro, tablero y bandeja excluyen las
  Canceladas: las cuotas pendientes dejan de cobrarse **sin borrarse** (si se revirtiera, volverían).
- Pagos y recibos se conservan; cambiar el plan de cuotas de una cancelada responde 409.
- `renovacion.disponibilidad` y `anexos.disponibilidad` ya rechazan las no Vigentes con su motivo.
- El tablero sigue excluyendo las canceladas de los vigentes de periodos anteriores; ahora que la
  fecha existe, podría contarlas hasta su cancelación (mejora futura, no en esta HU).
- El estado del cliente (Cliente/Prospecto) no cambia al cancelar.

## D6 — Interfaz

- Detalle: botón «Cancelar póliza» (`btn`, en `det-actions`) sólo con `puede_cancelar` y
  disponibilidad; abre `CancelarPolizaDialogo` (`Modal`) con fecha (`min` inicio o hoy, `max`
  hoy), motivo (`/parametros/motivos?accion=cancelacion&activo=true`) y observación. Sin motivos:
  aviso y enlace a `/configuracion/motivos`.
- Póliza cancelada: aviso (`aviso-wn`) bajo el encabezado con fecha, motivo, observación y quién;
  si vino de la importación sin datos, «Cancelada en el sistema anterior».
- Listado: chip «Canceladas» (`estado=cancelada`). No se agrega la acción al listado: cancelar
  exige leer la póliza y escribir una observación, mejor desde el detalle.
