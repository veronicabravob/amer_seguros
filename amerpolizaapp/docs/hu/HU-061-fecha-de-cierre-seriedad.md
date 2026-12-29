# HU-061 — Fecha de cierre (adjudicación) en pólizas de seriedad de la oferta

|  |  |
|---|---|
| **Épica** | E13 — Cartera y seguimiento (pedido de AMER, 07-dic) |
| **Prioridad** | Should |
| **Depende de** | HU-005 (ramos), HU-044 (Cumplimiento), HU-038 («Para hoy») |
| **Tipo** | Funcionalidad nueva |
| **Estado** | **Confirmada por AMER (29-dic)** — ver «Respuestas de AMER» |

## Historia

**Como** asesor de AMER
**quiero** registrar en las pólizas de Cumplimiento – Seriedad de la oferta la fecha de cierre del
proceso (la adjudicación del contrato) y su resultado
**para** hacer seguimiento a esa fecha y saber si el cliente ganó el contrato (y ofrecerle las
pólizas de cumplimiento del contrato).

## Pedido (07-dic)

«En la opción del ramo Cumplimiento – subramo Seriedad, que se pueda colocar una fecha de cierre
para hacer seguimiento de esa fecha, que es la adjudicación de ese contrato, y así saber si se
gana.»

## Criterios de aceptación

### CA-1 — Campo en la póliza
**CUANDO** la póliza es de un ramo marcado «Pide fecha de cierre» (Cumplimiento – Seriedad)
**ENTONCES** en la emisión y en la edición aparece **Fecha de adjudicación** (opcional al emitir).

### CA-2 — Ramos que la piden
En Configuración → Ramos, una casilla «Pide fecha de cierre (adjudicación)». La migración la marca
en los subramos de Cumplimiento cuyo nombre contiene «seriedad».

### CA-3 — Seguimiento
- «Para hoy» muestra las adjudicaciones de los **próximos 5 días** y las **vencidas sin resultado**.
- La lista de pólizas tiene el filtro «Adjudicación: por vencer / sin resultado».

### CA-4 — Resultado
Después de la fecha se registra el **resultado**: Ganado, Perdido o Desierto/Aplazado (con nueva
fecha), con una observación. Queda en la actividad de la póliza.

### CA-5 — Ganado
**CUANDO** el resultado es Ganado
**ENTONCES** la plataforma sugiere «Crear póliza de cumplimiento del contrato» para el mismo
cliente (abre el asistente con el cliente y la aseguradora llenos).

### CA-6 — Exportación
La exportación de pólizas incluye «Fecha de cierre» y «Resultado de la adjudicación».

## Datos (borrador)

`Ramo.pide_fecha_cierre`; `Poliza.fecha_cierre`, `resultado_adjudicacion` y
`observacion_adjudicacion`.

## Respuestas de AMER (29-dic)

- **P-1** — Sólo **Seriedad de la oferta**. Se registra la fecha de adjudicación.
- **P-2** — **Fecha y resultado.**
- **P-3** — **5 días** de anticipación.
- **P-4** — No se preguntó en el cuestionario. *(Supuesto: se deja el atajo «Crear póliza de
  cumplimiento del contrato»; es opcional y no estorba.)*
