# HU-045 — Cancelar una póliza vigente con motivo y observación

|  |  |
|---|---|
| **Épica** | E11 — Ajustes pedidos por AMER (30-nov) |
| **Prioridad** | Must |
| **Depende de** | HU-006 (motivos), HU-013 (detalle), HU-016 (renovación), HU-020 (permisos), HU-027 (anexos), HU-030 (historial), HU-033 (cuotas y cartera) |
| **Tipo** | Acción nueva sobre la póliza |

## Historia

**Como** administradora de la agencia
**quiero** cancelar una póliza vigente indicando el motivo y una observación
**para** que deje de cobrarse y quede claro por qué, cuándo y quién la canceló.

## Pedido textual de AMER (30-nov)

«En las pólizas ya creadas, en la opción que están vigentes colocar otra opción que se pueda poner
cancelada y que se pueda colocar como una observación de motivo».

## Contexto

El estado `Cancelada` ya existía y lo respetaban anexos, renovación, cuotas (no se cobran), Por
cobrar, avisos de cobro y tablero, pero no había cómo cancelar desde la aplicación: sólo llegaban
canceladas desde la importación, sin fecha ni motivo. El catálogo de motivos (HU-006) ya tenía la
marca «Cancelación».

## Criterios de aceptación

### CA-1 — Cancelar
**CUANDO** el Administrador abre una póliza en vigor (Vigente o Por vencer) y usa «Cancelar póliza»
**ENTONCES** el diálogo pide la fecha (hoy por omisión), un motivo del catálogo marcado
«Cancelación» y una observación obligatoria; al confirmar la póliza queda Cancelada con la fecha,
el motivo, la observación, quién y cuándo, y el historial registra el cambio de estado.

### CA-2 — Validaciones
**CUANDO** falta la observación, el motivo no es de cancelación o está inactivo, o la fecha es
futura o anterior al inicio de la vigencia (si la póliza aún no empieza, sólo se admite hoy)
**ENTONCES** el sistema responde 422 en el campo y la póliza sigue Vigente.

### CA-3 — Sólo pólizas en vigor
**CUANDO** la póliza ya está cancelada, renovada o vencida
**ENTONCES** no se ofrece «Cancelar póliza» y el API responde 409 `no_cancelable`.

### CA-4 — Sin motivos
**CUANDO** no hay motivos activos de cancelación
**ENTONCES** el diálogo lo dice y enlaza a Configuración › Motivos (o pide al administrador
configurarlos, si el usuario no gestiona parámetros).

### CA-5 — Lo que se ve
**CUANDO** se abre una póliza cancelada
**ENTONCES** el detalle muestra «Póliza cancelada» con fecha, motivo, quién y la observación (o
«en el sistema anterior» si vino de la importación sin datos), y el listado tiene el chip
«Canceladas» con su contador.

### CA-6 — Efectos
**CUANDO** se cancela una póliza
**ENTONCES** sus cuotas pendientes dejan de cobrarse (no se borran), los pagos registrados se
conservan y ya no se puede renovar ni registrar anexos. Un motivo usado ya no se elimina del
catálogo: se inactiva.

### CA-7 — Devolución de prima a prorrata (respuesta de AMER)
**CUANDO** se cancela una póliza
**ENTONCES** el diálogo muestra, para la fecha elegida, los días de vigencia, causados y no causados,
la prima neta y el IVA no causados y el **total a devolver** = prima con IVA × días no causados /
días de vigencia (los gastos de expedición no se devuelven). El valor se puede editar (la
aseguradora puede liquidar distinto) y se guarda con la cancelación; el detalle y el historial lo
muestran. El **ajuste de comisión** sugerido (comisión × no causados / vigencia) se calcula y se
guarda; sólo lo ve y lo edita quien tiene `comisiones.ver`.

Ejemplo de AMER: póliza de 365 días cancelada a los 200 → se devuelve la prima con IVA de 165 días.

### CA-8 — Reactivar (respuesta de AMER)
**CUANDO** una póliza cancelada (p. ej. por no pago) se vuelve a pagar y la aseguradora la reactiva
**ENTONCES** «Reactivar póliza» (mismo permiso que cancelar) pide fecha (hoy por omisión, ni futura
ni anterior a la cancelación) y una observación obligatoria; la póliza vuelve a Vigente, sus cuotas
pendientes vuelven a cobrarse y la cancelación queda en el historial con su devolución anulada. Si
la vigencia ya terminó se reactiva igual y se ve Vencida. Después se puede volver a cancelar.

## Reglas de negocio

- RN-1 — Permiso `polizas.cancelar` (cancelar, ver la devolución sugerida y reactivar), hoy sólo
  para el Administrador. AMER pidió también el «perfil técnico», que no existe en la aplicación
  (roles: Administrador, Asesor comercial, Cobros, Recepción): no se crea hasta que AMER defina
  qué hace.
- RN-2 — La cancelación se revierte con «Reactivar póliza»; cada cancelación y reactivación queda
  en el historial.
- RN-3 — La devolución es un registro: no cambia la liquidación de la póliza ni las cuotas ya
  pagadas, y el ajuste de comisión no se descuenta todavía de las comisiones por cobrar (HU-036).

## Datos y API

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/polizas/{id}/cancelacion/propuesta?fecha=` | Devolución sugerida (ajuste de comisión sólo con `comisiones.ver`); 422 si la fecha no es válida |
| POST | `/api/polizas/{id}/cancelar` | `{fecha, motivo_id, observacion, valor_devolucion?, ajuste_comision?}` → 200 con el detalle; 422 por campo; 409 `no_cancelable`; 403 sin `polizas.cancelar` |
| POST | `/api/polizas/{id}/reactivar` | `{fecha?, observacion}` → 200 con el detalle; 422 por campo; 409 `no_reactivable` |
| GET | `/api/polizas/{id}` | `cancelar` y `reactivar` `{disponible, motivo}`, `puede_cancelar` y `cancelacion` (con la devolución) |
| GET | `/api/polizas?estado=cancelada` y `/resumen` | Chip y conteo `cancelada` |

Migraciones: `polizas/0015_cancelacion_de_poliza` (campos en la póliza) y
`polizas/0016_historial_de_cancelaciones`, que los pasa a `CancelacionPoliza` (historial con la
devolución y la reactivación) y los quita de la póliza; ambas reversibles.

## Notas de diseño

Ver `openspec/changes/archive/*-hu-045-cancelar-poliza/design.md` y
`openspec/changes/archive/*-hu-044-045-respuestas-amer/design.md`. La cancelación vive en un
historial para poder reactivar sin perder la anterior; la vigente es la que no está reactivada. La
operación es atómica con bloqueo de la fila y escribe eventos `cambiar_estado` (Vigente ↔
Cancelada) que el historial muestra como «Cambio de estado», con la devolución. La acción vive en
el detalle (no en el listado) porque exige leer la póliza y escribir la observación.

## Respuestas de AMER (30-nov)

1. ¿Quién cancela? **Administrador y «perfil técnico»** → por ahora sólo Administrador (RN-1).
2. ¿Revertir? **Sí** (cancelada por no pago, el cliente paga y se reactiva) → CA-8.
3. ¿Devolución? **Sí, a prorrata** de la prima no causada; la agencia suele devolver la comisión de
   esa prima → CA-7.

## Preguntas abiertas para AMER

1. ¿Qué hace el «perfil técnico» y qué más puede hacer además de cancelar y reactivar?
2. ¿Los gastos de expedición se devuelven alguna vez? Hoy no se incluyen en la devolución.
3. ¿El ajuste de comisión debe descontarse de las comisiones por cobrar a la aseguradora (HU-036)?
   Hoy se calcula y se guarda, pero no toca esa cartera.
4. ¿La devolución al cliente se debe registrar como un pago/egreso en caja? Hoy es sólo un valor de
   la cancelación.
5. ¿Se puede cancelar una póliza ya vencida? Hoy no: para eso está el motivo de no renovación.
6. ¿El tablero debe contar la póliza como vigente hasta su fecha de cancelación en los periodos
   anteriores? Hoy las canceladas se excluyen siempre.

## Hecho cuando

- [x] Unitarias: cancelación, validaciones, disponibilidad, permisos, efectos, chip, devolución a
  prorrata (con el ejemplo de AMER), reactivación, migración al historial y API
  (`apps/polizas/tests/test_cancelacion.py`, `test_migracion_cancelaciones.py`, matriz de permisos).
- [x] Vitest: diálogos de cancelar (con la devolución) y reactivar, aviso, chip y validaciones.
- [x] E2E `e2e/specs/hu-045-cancelar-poliza.spec.ts`, un test por escenario.
