# HU-059 — Plan de pago de la póliza: forma de pago, número de cuotas y día de pago

|  |  |
|---|---|
| **Épica** | E13 — Cartera y seguimiento (pedidos de AMER, 06, 07 y 29-dic) |
| **Prioridad** | Must |
| **Depende de** | HU-033 (cuotas y cartera), HU-056 (editar póliza), HU-058 (pago al peso) |
| **Tipo** | Cambio de reglas de HU-033 (RN-1, RN-2, RN-8) |
| **Estado** | **Pendiente de confirmación de AMER** (ver «Preguntas para AMER») |

## Historia

**Como** persona de cartera
**quiero** registrar en la póliza la forma de pago, el número de cuotas y **el día de pago** que
acordó el cliente
**para** que cada cuota venza el día real del acuerdo y el recordatorio (HU-060) llegue ese día.

## Pedidos

- **06-dic:** al validar cómo va a ser el pago, elegir **Financiado** o **Contado**. Si es
  financiado, poner el **número de cuotas (1 a 12)** y el **día de pago de cada mes** (p. ej. el 5).
- **29-dic:** en **Prima y cobro**, junto a **Periodicidad del pago**, poner la **fecha de pago**
  («Periodicidad: mensual — Fecha: 16 de cada mes»), porque cada póliza tiene un día distinto. Si
  la póliza es **financiada o con acuerdo de pago**, poner el **número de cuotas**. El día aplica a
  **mensual, bimestral, trimestral y semestral**: los acuerdos de pago se hacen para días fijos.

## Qué hay hoy (HU-033)

- Prima y cobro (emisión y Editar póliza) tiene **Periodicidad del pago** (Única, Anual,
  Semestral, Trimestral, Bimestral, Mensual). La forma de pago (Contado, Financiado, Fraccionado)
  se deduce de la periodicidad.
- El número de cuotas **sale de la vigencia** (Mensual en 12 meses = 12 cuotas) y cada cuota vence
  **30 días después del inicio de su periodo**. No se puede elegir el número de cuotas ni el día.

## Criterios de aceptación

### CA-1 — Día de pago junto a la periodicidad
**CUANDO** en Prima y cobro (al emitir o en Editar póliza) la periodicidad es Mensual, Bimestral,
Trimestral, Semestral o Anual
**ENTONCES** aparece al lado el campo **Día de pago** (1 a 31, «de cada mes» o «de cada periodo»)
y cada cuota vence ese día del mes que le corresponde. Ejemplo: Mensual, día 16, inicio 3-ene →
cuotas el 16-ene, 16-feb, 16-mar…
- Si el mes no tiene ese día (31 en febrero), la cuota vence el último día del mes.
- Si se deja vacío, se usa la regla de hoy (30 días después del inicio del periodo).
- Con periodicidad **Única (contado)** el campo no aparece: la única cuota vence en su fecha de
  pago (por omisión, 30 días después del inicio).

### CA-2 — Forma de pago y número de cuotas
**CUANDO** la forma de pago es **Financiado** o **Acuerdo de pago**
**ENTONCES** se habilita **Número de cuotas** (1 a 12, obligatorio), con el valor que da la
vigencia como propuesta (Mensual en 12 meses = 12). Si es **Contado**, la póliza tiene una sola
cuota y no se pide número ni día.

### CA-3 — Vista previa
Antes de guardar se ven las cuotas que resultan (número, fecha, valor). Las cuotas son **iguales, al
peso**; la diferencia de redondeo va en la última y la suma es el total a pagar (RN-3 de HU-033).

### CA-4 — Lo pagado no se toca
**CUANDO** la póliza ya tiene pagos y se cambia el día, el número de cuotas o la periodicidad
**ENTONCES** se conservan las cuotas con abonos y sólo se reparte el saldo pendiente en las cuotas
nuevas (RN-5 de HU-033). La vista previa avisa: «Ya hay $ X pagados; el plan nuevo reparte los
$ Y pendientes».

### CA-5 — Se ve en la póliza y en Por cobrar
La pestaña Cobros y el detalle muestran el plan en una línea: «Financiado · Mensual · 10 cuotas ·
día 16». El cambio queda en la actividad de la póliza (antes → después y quién lo hizo).

### CA-6 — Importadas y existentes
Las pólizas ya cargadas conservan su plan y quedan sin día de pago (regla de 30 días). Cartera las
ajusta póliza por póliza en Editar póliza.

## Reglas de negocio

- RN-1 — Formas de pago: **Contado** (1 cuota), **Financiado** y **Acuerdo de pago** (1 a 12
  cuotas). «Fraccionado» se conserva en las pólizas que ya lo tienen (ver P-2).
- RN-2 — Las cuotas son consecutivas según la periodicidad (cada 1, 2, 3, 6 o 12 meses) y vencen
  el día de pago.
- RN-3 — Máximo 12 cuotas, aunque la vigencia sea mayor.
- RN-4 — Un plan nuevo nunca borra ni rebaja lo pagado (HU-033 RN-5).
- RN-5 — El recordatorio de HU-060 se calcula sobre estas fechas.

## Datos y API (borrador)

- `Poliza`: `numero_cuotas` (1–12, vacío = lo que da la vigencia) y `dia_pago` (1–31, vacío =
  regla de 30 días); `forma_pago` suma «Acuerdo de pago».
- Emisión (`POST /api/polizas/emitir`) y edición (`PUT /api/polizas/{id}`) reciben los dos campos
  nuevos en Prima y cobro.
- `POST /api/polizas/{id}/plan-de-pago/vista-previa`: las cuotas que resultarían, sin guardar.

## Preguntas para AMER

- **P-1** — La primera cuota, ¿vence el mismo mes del inicio si el día aún no ha pasado, o siempre
  el mes siguiente? *(Supuesto: el primer «día de pago» que cae en o después del inicio de
  vigencia.)*
- **P-2** — «Acuerdo de pago», ¿es una forma de pago distinta de «Financiado» (financiado = con
  financiera; acuerdo = cuotas directas con la aseguradora)? ¿Se deja de usar «Fraccionado»?
  *(Supuesto: Contado, Financiado y Acuerdo de pago; Fraccionado sólo en las existentes.)*
- **P-3** — ¿Las cuotas son siempre iguales, o a veces hay una cuota inicial distinta?
  *(Supuesto: iguales.)*
- **P-4** — ¿El rol Cobros (que no puede editar la póliza) también debe poder cambiar el día y las
  cuotas? *(Supuesto: sí, desde la pestaña Cobros con el mismo formulario.)*

*Respondida el 29-dic:* se usan todas las periodicidades (mensual, bimestral, trimestral,
semestral) con día fijo, no sólo mensual.
