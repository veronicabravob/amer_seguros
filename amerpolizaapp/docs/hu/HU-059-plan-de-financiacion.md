# HU-059 — Plan de pago de la póliza: contado o financiado en cuotas con día fijo

|  |  |
|---|---|
| **Épica** | E13 — Cartera y seguimiento (pedidos de AMER, 06 y 07-dic) |
| **Prioridad** | Must |
| **Depende de** | HU-033 (cuotas y cartera), HU-058 (pago al peso) |
| **Tipo** | Cambio de reglas de HU-033 (RN-1, RN-2, RN-8) |
| **Estado** | **Pendiente de confirmación de AMER** (ver «Preguntas para AMER») |

## Historia

**Como** persona de cartera
**quiero** definir, después de emitida la póliza, si se paga de contado o financiada, en cuántas
cuotas y qué día de cada mes vence cada una
**para** que el plan de cuotas de la plataforma sea el que de verdad acordó el cliente con la
aseguradora y cobrar cada mes sobre esas fechas.

## Pedido (06-dic, resumido)

Se sube la póliza (por ejemplo de autos). Cuando cartera valida cómo va a ser el pago, elige el
método: **1. Financiado** o **2. Contado** (paga de una). Si es Financiado se habilitan **el número
de cuotas (de 1 a 12, máximo 12)** y **el día de pago de cada mes** (por ejemplo, el 5).

## Qué hay hoy (HU-033)

- La póliza tiene **forma de pago** (Contado, Financiado, Fraccionado) y **periodicidad** (Única,
  Anual, Semestral, Trimestral, Bimestral, Mensual).
- El número de cuotas **sale de la vigencia** (Mensual en 12 meses = 12 cuotas) y cada cuota vence
  **30 días después del inicio de su periodo**. No se puede elegir el número de cuotas ni el día.
- Cambiar la periodicidad exige permiso de **editar la póliza**: el rol Cobros no puede.

## Criterios de aceptación

### CA-1 — Contado
**CUANDO** cartera elige «Contado»
**ENTONCES** la póliza queda con **una sola cuota** por el total a pagar, que vence en la fecha de
pago (por omisión, 30 días después del inicio; editable).

### CA-2 — Financiado
**CUANDO** cartera elige «Financiado»
**ENTONCES** se habilitan:
- **Número de cuotas**: lista de 1 a 12 (obligatorio; no acepta más de 12).
- **Día de pago**: de 1 a 31 (obligatorio). Si el mes no tiene ese día (31 en febrero), la cuota
  vence el último día del mes.
- **Primera cuota**: el mes de la primera cuota (por omisión, el primer mes en que ese día cae
  después del inicio de la póliza; ver pregunta P-1).

y la vista previa muestra las cuotas (número, fecha, valor) **antes de guardar**.

### CA-3 — Valores de las cuotas
Las cuotas son **iguales, al peso**; la diferencia de redondeo va en la última, y la suma es el total
a pagar (RN-3 de HU-033).

### CA-4 — Lo pagado no se toca
**CUANDO** la póliza ya tiene pagos y se cambia el plan
**ENTONCES** se conservan las cuotas con abonos y sólo se rehace el saldo pendiente en las cuotas
nuevas (RN-5 de HU-033). La vista previa avisa: «Ya hay $ X pagados; el plan nuevo reparte los
$ Y pendientes».

### CA-5 — Quién lo cambia
Lo pueden definir los roles con **cobros.registrar** (Cobros, Administrador) aunque no puedan editar
la póliza. Queda en la actividad de la póliza: plan anterior → plan nuevo, y quién lo hizo.

### CA-6 — Al emitir
El asistente de emisión sigue proponiendo el plan como hoy (forma de pago y periodicidad). Cartera
lo ajusta después desde la pestaña Cobros con este formulario.

### CA-7 — Importadas y existentes
Las pólizas ya cargadas conservan su plan. Cartera puede cambiarlo póliza por póliza con este
formulario.

## Reglas de negocio

- RN-1 — Métodos: **Contado** (1 cuota) y **Financiado** (1 a 12 cuotas mensuales con día fijo).
  «Fraccionado» y las periodicidades Semestral, Trimestral y Bimestral se conservan en las pólizas
  que ya las tienen (ver P-3).
- RN-2 — Las cuotas financiadas son **mensuales y consecutivas**, desde la primera cuota.
- RN-3 — Máximo 12 cuotas, aunque la vigencia sea mayor.
- RN-4 — Un plan nuevo nunca borra ni rebaja lo pagado (HU-033 RN-5).

## Datos y API (borrador)

- `Poliza`: `numero_cuotas` (1–12), `dia_pago` (1–31) y `primera_cuota` (fecha), además de la
  `forma_pago` actual.
- `PUT /api/polizas/{id}/plan-de-pago`: `{forma_pago, numero_cuotas, dia_pago, primera_cuota}`.
  Exige `cobros.registrar`; 409 si la póliza está cancelada.
- `POST /api/polizas/{id}/plan-de-pago/vista-previa`: las cuotas que resultarían, sin guardar.

## Preguntas para AMER

- **P-1** — La primera cuota de un financiado, ¿vence el mes siguiente a la emisión o el mismo mes
  si el día aún no ha pasado? *(Supuesto: el primer «día de pago» después del inicio de vigencia.)*
- **P-2** — ¿Las cuotas son siempre iguales, o la aseguradora a veces cobra una primera cuota
  distinta (cuota inicial)? *(Supuesto: iguales.)*
- **P-3** — ¿Siguen usando Semestral, Trimestral o Bimestral, o todo financiado es mensual?
  *(Supuesto: todo financiado es mensual; las existentes se conservan.)*
- **P-4** — ¿El financiado lo cobra AMER o la financiera/aseguradora? Si es la financiera, ¿cartera
  igual quiere hacer el seguimiento mes a mes? *(Supuesto: sí, igual se hace seguimiento.)*
