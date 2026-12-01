# Diseño — respuestas de AMER a HU-044 y HU-045

## D1 — Número único por aseguradora, advertencia entre aseguradoras

Reemplaza la D2 de HU-044. `emision.poliza_con_numero(numero, aseguradora_id)` busca en la misma
aseguradora; `validar_numero(numero, aseguradora)` responde `disponible = False` y
`misma_aseguradora = True` sólo en ese caso; en otra aseguradora (o sin aseguradora) responde
`disponible = True` con la póliza existente y un mensaje de advertencia. `crear_poliza` (emisión y
renovación) responde `409` sólo en la misma aseguradora: coincide con la restricción de la base
(aseguradora, número normalizado), que no cambia. El asistente consulta con debounce al cambiar el
número **o la aseguradora**; el aviso se marca `data-bloquea` y sólo bloquea si es de la misma
aseguradora.

## D2 — Contrato exigido en Cumplimiento

Migración de datos `catalogos/0010`: reconoce la línea por su nombre normalizado sin separadores
(`cumplimiento`), agrega `contrato` conservando los demás documentos en el orden de la lista fija,
no hace nada si ya lo tiene o si la línea no existe, y la reversa quita sólo el contrato. La
semilla de demostración no se cambia: sigue dejando Cumplimiento sin documentos para no exigir el
contrato en las emisiones de prueba (la migración aplica a las bases reales). Después se ajusta en
Configuración › Ramos principales.

## D3 — La renovación copia el contrato

`documentos.HEREDABLES` incluye el contrato y `SIEMPRE_HEREDADOS = (contrato,)`: al renovar se
copia el contrato vigente más reciente de la póliza anterior aunque la línea no lo exija, salvo que
se cargue uno nuevo. Si la línea lo exige, `requeridos` lo marca `poliza_anterior` (cuenta como
entregado). El asistente lo explica en «Documentos adicionales» de la renovación.

## D4 — Historial de cancelaciones

La cancelación sale de la póliza a `CancelacionPoliza` (póliza, fecha, motivo, observación,
devolución y ajuste sugeridos y registrados, días, reactivación). Es necesario para reactivar sin
perder la cancelación anterior y para volver a cancelar después. La migración `polizas/0016` crea
el modelo, copia los datos de 0015 (fecha, motivo, observación, quién y cuándo) y quita los campos
de la póliza; su reversa los devuelve desde la cancelación vigente. La vigente es la que no tiene
`reactivada_en` (a lo sumo una, porque sólo se cancela una póliza Vigente).

## D5 — Devolución a prorrata

`cancelacion.devolucion(poliza, fecha)`: vigencia = fin − inicio en días (mínimo 1),
causados = fecha − inicio acotado a [0, vigencia], no causados = vigencia − causados,
fracción = no causados / vigencia. Prima neta no causada = prima neta × fracción; IVA no causado
= (prima anual − prima neta) × fracción; total = suma, redondeado al centavo (ROUND_HALF_UP).
**Los gastos de expedición no se devuelven** (se causan al expedir; pregunta abierta). Ajuste de
comisión = comisión de la agencia × fracción. `GET /{id}/cancelacion/propuesta?fecha=` lo calcula
para el diálogo (ajuste en `null` sin `comisiones.ver`). Al cancelar se guardan el sugerido y el
registrado: `valor_devolucion` editable entre 0 y el total a pagar; `ajuste_comision` editable entre
0 y la comisión sólo con `comisiones.ver` (sin él se guarda el sugerido). El evento de la bitácora
lleva `cambios.devolucion` para que el historial la muestre. No se toca la cartera de comisiones
por cobrar (pregunta abierta).

## D6 — Reactivar

`POST /{id}/reactivar` con `polizas.cancelar`: sólo una póliza Cancelada; fecha por omisión hoy,
no futura ni anterior a la fecha de la cancelación vigente; observación obligatoria. Completa la
reactivación en la cancelación vigente (que deja de serlo: su devolución queda anulada), vuelve la
póliza a Vigente y escribe un `cambiar_estado` Cancelada → Vigente. Una cancelada importada sin
registro también se reactiva (sólo el evento). Si la vigencia ya terminó se reactiva igual y el
estado por fechas la muestra Vencida. Las cuotas vuelven a cobrarse solas porque `se_cobra` depende
del estado.

## D7 — Permiso

`polizas.cancelar` sigue sólo para el Administrador y cubre cancelar, ver la propuesta y
reactivar. AMER pidió también el «perfil técnico», que no existe: no se crea hasta saber qué hace.
