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

## Reglas de negocio

- RN-1 — Permiso `polizas.cancelar`, hoy sólo para el Administrador (sobre cualquier póliza).
- RN-2 — La cancelación no se revierte en esta HU.
- RN-3 — La fecha de cancelación es informativa: no recalcula la prima ni genera devoluciones.

## Datos y API

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/api/polizas/{id}/cancelar` | `{fecha, motivo_id, observacion}` → 200 con el detalle; 422 por campo; 409 `no_cancelable`; 403 sin `polizas.cancelar` |
| GET | `/api/polizas/{id}` | Nuevos `cancelar {disponible, motivo}`, `puede_cancelar` y `cancelacion` |
| GET | `/api/polizas?estado=cancelada` y `/resumen` | Chip y conteo `cancelada` |

Migración `polizas/0015_cancelacion_de_poliza`: `fecha_cancelacion`, `motivo_cancelacion`,
`observacion_cancelacion`, `cancelada_por` y `cancelada_en` en `Poliza`.

## Notas de diseño

Ver `openspec/changes/archive/*-hu-045-cancelar-poliza/design.md`. La cancelación se guarda en la
póliza (es única y no se revierte), la operación es atómica con bloqueo de la fila y escribe un
evento `cambiar_estado` que el historial muestra como «Cambio de estado» (Vigente → Cancelada). La
acción vive en el detalle (no en el listado) porque exige leer la póliza y escribir la observación.

## Preguntas abiertas para AMER

1. ¿Quién puede cancelar? Hoy sólo el Administrador. ¿También el Asesor comercial sus pólizas?
2. ¿Se necesita **revertir** una cancelación hecha por error? Hoy no se puede desde la aplicación.
3. ¿La cancelación genera devolución de prima o ajuste de comisión con la aseguradora? Hoy la
   fecha es informativa y la liquidación no cambia.
4. ¿Se puede cancelar una póliza ya vencida (p. ej. para registrar el motivo)? Hoy no: para eso
   está el motivo de no renovación.
5. ¿El tablero debe contar la póliza como vigente hasta su fecha de cancelación en los periodos
   anteriores? Hoy las canceladas se excluyen siempre.

## Hecho cuando

- [x] Unitarias: cancelación, validaciones, disponibilidad, permisos, efectos, chip y API
  (`apps/polizas/tests/test_cancelacion.py`, matriz de permisos).
- [x] Vitest: diálogo, aviso, chip y validaciones de fecha.
- [x] E2E `e2e/specs/hu-045-cancelar-poliza.spec.ts`, un test por escenario.
