# HU-059 — Plan de pago de la póliza: forma de pago, número de cuotas y día de pago

|  |  |
|---|---|
| **Épica** | E13 — Cartera y seguimiento (pedidos de AMER, 06, 07 y 29-dic) |
| **Prioridad** | Must |
| **Depende de** | HU-033 (cuotas y cartera), HU-056 (editar póliza), HU-058 (pago al peso) |
| **Tipo** | Cambio de reglas de HU-033 (RN-1, RN-2, RN-8) |
| **Estado** | **Confirmada por AMER (29-dic)**, queda una duda menor (P-5) |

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
y cada cuota vence ese día del mes que le corresponde. **La primera cuota vence el mismo mes de la
emisión** (respuesta P-1). Ejemplo: Mensual, día 16, emisión 3-ene → cuotas el 16-ene, 16-feb,
16-mar…
- **Máximo 15 días para la primera cuota:** el cliente tiene a lo sumo 15 días desde la emisión
  para pagarla (emisión 10-dic → primera cuota a más tardar el 25-dic). Si el día de pago elegido
  queda más lejos, la pantalla lo advierte (ver P-5).
- Si el mes no tiene ese día (31 en febrero), la cuota vence el último día del mes.
- Si se deja vacío, se usa la regla de hoy (30 días después del inicio del periodo).
- Con periodicidad **Única (contado)** el campo no aparece: la única cuota vence en su fecha de
  pago (por omisión, 30 días después del inicio).

### CA-2 — Forma de pago y número de cuotas
**CUANDO** la forma de pago es **Financiado** o **Acuerdo de pago**
**ENTONCES** se habilita **Número de cuotas** (1 a 12, obligatorio), con el valor que da la
vigencia como propuesta (Mensual en 12 meses = 12). Si es **Contado**, la póliza tiene una sola
cuota y no se pide número ni día.

### CA-3 — Vista previa y valores
Antes de guardar se ven las cuotas que resultan (número, fecha, valor).
- **Contado y Financiado:** cuotas **iguales, al peso**; la diferencia de redondeo va en la última y
  la suma es el total a pagar (RN-3 de HU-033). Así son, por ejemplo, todas las de autos.
- **Acuerdo de pago:** las cuotas a veces **no son iguales** (pyme, cumplimiento): la vista previa
  propone cuotas iguales y cartera puede **cambiar el valor de cada una**; no deja guardar si la
  suma no da el total a pagar («Faltan $ X» / «Sobran $ X»).

### CA-4 — Lo pagado no se toca
**CUANDO** la póliza ya tiene pagos y se cambia el día, el número de cuotas o la periodicidad
**ENTONCES** se conservan las cuotas con abonos y sólo se reparte el saldo pendiente en las cuotas
nuevas (RN-5 de HU-033). La vista previa avisa: «Ya hay $ X pagados; el plan nuevo reparte los
$ Y pendientes».

### CA-5 — También desde Cobros
El rol Cobros (que no edita la póliza) cambia la forma de pago, el número de cuotas y el día de
pago desde la pestaña Cobros, con el mismo formulario y la misma vista previa.

### CA-6 — Se ve en la póliza y en Por cobrar
La pestaña Cobros y el detalle muestran el plan en una línea: «Financiado · Mensual · 10 cuotas ·
día 16». El cambio queda en la actividad de la póliza (antes → después y quién lo hizo).

### CA-7 — Importadas y existentes
Las pólizas ya cargadas conservan su plan y quedan sin día de pago (regla de 30 días). Cartera las
ajusta póliza por póliza en Editar póliza.

## Reglas de negocio

- RN-1 — Formas de pago: **Contado** (1 cuota), **Financiado** y **Acuerdo de pago** (1 a 12
  cuotas). «Fraccionado» se conserva en las pólizas que ya lo tienen (ver P-2).
- RN-2 — Las cuotas son consecutivas según la periodicidad (cada 1, 2, 3, 6 o 12 meses) y vencen
  el día de pago.
- RN-3 — Máximo 12 cuotas, aunque la vigencia sea mayor.
- RN-3b — Sólo en Acuerdo de pago las cuotas pueden tener valores distintos; siempre suman el total.
- RN-4 — Un plan nuevo nunca borra ni rebaja lo pagado (HU-033 RN-5).
- RN-5 — El recordatorio de HU-060 se calcula sobre estas fechas, también cuando financia una
  financiera o la aseguradora: cartera siempre hace el seguimiento.

## Datos y API (borrador)

- `Poliza`: `numero_cuotas` (1–12, vacío = lo que da la vigencia) y `dia_pago` (1–31, vacío =
  regla de 30 días); `forma_pago` suma «Acuerdo de pago».
- Emisión (`POST /api/polizas/emitir`) y edición (`PUT /api/polizas/{id}`) reciben los dos campos
  nuevos en Prima y cobro.
- `POST /api/polizas/{id}/plan-de-pago/vista-previa`: las cuotas que resultarían, sin guardar.
- `PUT /api/polizas/{id}/plan-de-pago` (permiso `cobros.registrar`): forma, cuotas, día y, en
  Acuerdo de pago, los valores de cada cuota.

## Respuestas de AMER (29-dic, Erika y cuestionario)

- **P-1 Primera cuota** — Vence **el mismo mes** de la emisión, en todas las agencias. Al cliente se
  le dan de 5 a 10 días después de financiar, y **máximo 15 días** para pagar la primera cuota.
- **P-2 Formas de pago** — Se dejan las tres: **Contado, Financiada y Acuerdo de pago**, teniendo en
  cuenta los días de pago.
- **P-3 Cuotas iguales** — Siempre iguales (autos); las que a veces varían son las de los
  **acuerdos de pago**, que se hacen a mano (pyme, cumplimiento). → CA-3.
- **P-4 Cobros cambia el plan** — Sí; el día de pago va junto a la periodicidad. → CA-5.
- **Periodicidad** — La mayoría mensual, algunas trimestrales. → El día aplica a todas.
- **Seguimiento** — Aunque financie una financiera o la aseguradora, siempre se hacen los
  recordatorios de pago.

### Duda que queda

- **P-5** — Si el día de pago ya pasó en el mes de emisión (emisión 10-dic, día de pago 5), ¿la
  primera cuota va el **día 5 del mes siguiente** o **15 días después de la emisión** (25-dic) y
  las demás el 5? *(Supuesto: 15 días después de la emisión para la primera y el día de pago para
  las demás.)*
