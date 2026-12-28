# HU-060 — Cuotas por vencer y recordatorio de pago con valor y link de la aseguradora

|  |  |
|---|---|
| **Épica** | E13 — Cartera y seguimiento (pedidos de AMER, 06-dic) |
| **Prioridad** | Must (parte A), Should (parte B) |
| **Depende de** | HU-033 (Por cobrar), HU-026 (notificaciones), HU-038 («Para hoy»), HU-059 |
| **Tipo** | Ampliación de HU-033 CA-7/CA-9 y HU-026 |
| **Estado** | **Pendiente de confirmación de AMER** (ver «Preguntas para AMER») |

## Historia

**Como** persona de cartera
**quiero** ver cada día las cuotas que vencen en los próximos 10 días y enviarle al cliente el
recordatorio con el valor y el link de pago de su aseguradora
**para** cobrar a tiempo todos los meses sin armar cada mensaje a mano.

## Pedido (06-dic, resumido)

- Como se cobra todos los meses, que la plataforma tenga un **listado de las pólizas con cuota en
  los próximos 10 días** para recordar la cartera; cuando el cliente paga, la cuota queda pagada, y
  el mes siguiente igual.
- Más adelante, que el sistema **envíe el recordatorio 8 días antes** de la fecha de pago, **con el
  link de pago y el valor**. El link se configura en la aseguradora (por ejemplo, Sura) y se pone
  solo en el mensaje.
- AMER compartió los dos mensajes que envía hoy por WhatsApp: el **recordatorio 8 días antes** y el
  de **riesgo de cancelación** (más de 60 días de mora).

## Qué hay hoy

- **Por cobrar** (Cobros) filtra por estado y por rango de fechas, pero no tiene un atajo «próximos
  10 días». «Para hoy» del tablero muestra cuotas vencidas y compromisos de pago.
- Registrar el pago marca la cuota pagada (HU-033; desde HU-058 funciona con el valor completo).
- Hay **avisos automáticos de cuota por vencer por correo** (HU-033 CA-9), **apagados** por omisión
  y **sin valor ni link**.
- La aseguradora ya tiene el campo **link de pago**.

## Parte A — Cuotas por vencer (Must)

### CA-1 — Atajo «Próximos 10 días»
**CUANDO** cartera abre Por cobrar
**ENTONCES** hay un atajo «Próximos 10 días» que muestra las cuotas con saldo que vencen de hoy a
hoy + 10, ordenadas por fecha, con cliente, póliza, aseguradora, cuota (n de N), valor y fecha.
El número de días se configura (10 por omisión).

### CA-2 — En «Para hoy»
El tablero muestra la tarjeta «Cuotas por vencer (10 días)» con el número y el valor total. Lleva a
Por cobrar con ese filtro.

### CA-3 — Marcar pagada desde el listado
Cada fila tiene «Registrar pago» (el mismo modal de la póliza, con la cuota ya elegida). Al pagarla
sale del listado.

## Parte B — Recordatorio al cliente (Should)

### CA-4 — Mensaje armado
**CUANDO** cartera pulsa «Enviar recordatorio» en una cuota
**ENTONCES** se abre el mensaje con: nombre del cliente, quién escribe (el usuario), número de póliza,
ramo, placa (si es de autos), **valor de la cuota**, **fecha límite**, **link de pago de la
aseguradora** y, si existe, el **número de recibo de la aseguradora**.

### CA-5 — Dos plantillas
- **Recordatorio**: para cuotas por vencer (8 días antes por omisión).
- **Riesgo de cancelación**: para cuotas con más de 60 días de mora; incluye la fecha límite para
  evitar la cancelación.

El texto de las plantillas se edita en Configuración (con campos como `{cliente}`, `{valor}`,
`{link}`).

### CA-6 — Envío por WhatsApp (recomendado para empezar)
«Enviar por WhatsApp» abre WhatsApp (web o del celular) **con el chat del cliente y el mensaje ya
escrito**; cartera sólo pulsa enviar. No necesita contratar nada. Queda en la bitácora de cobro una
gestión «Recordatorio enviado por WhatsApp».

### CA-7 — Envío automático (fase posterior)
El envío automático 8 días antes funciona hoy **por correo** (HU-033 CA-9, al encenderlo), y se
amplía con el valor y el link. El envío **automático por WhatsApp** exige la API de WhatsApp
Business (Meta), con costo por mensaje y plantillas aprobadas por Meta: queda para una HU
posterior si AMER lo decide (P-1).

### CA-8 — Sin link
Si la aseguradora no tiene link de pago, el mensaje no lo incluye y la pantalla avisa «La
aseguradora no tiene link de pago configurado».

## Reglas de negocio

- RN-1 — Sólo se envían recordatorios a clientes que autorizaron avisos de cobro (HU-026).
- RN-2 — Un recordatorio por cuota y plantilla; volver a enviarlo pide confirmación.
- RN-3 — El valor es el saldo de la cuota al peso (HU-058).

## Datos y API (borrador)

- `GET /api/cobros/por-cobrar?proximos=10`.
- `Cuota.numero_recibo_aseguradora` (opcional, ver P-3).
- `PlantillaCobro` (recordatorio, riesgo de cancelación) editable en Configuración.
- `GET /api/cuotas/{id}/recordatorio?plantilla=…` → `{texto, telefono, enlace_whatsapp}`.

## Preguntas para AMER

- **P-1** — Canal: ¿empezamos con el botón «Enviar por WhatsApp» (mensaje armado, lo envía
  cartera) y dejamos el automático para después? ¿Quieren además encender el correo automático?
  *(Supuesto: botón de WhatsApp ahora; correo automático opcional.)*
- **P-2** — ¿10 días para el listado y 8 días para el recordatorio, o lo mismo para los dos?
- **P-3** — El **número de recibo** que pide Sura para pagar, ¿es uno por cuota o uno por póliza?
  ¿Quién lo carga en la plataforma y cuándo?
- **P-4** — El mensaje de **riesgo de cancelación**: ¿desde cuántos días de mora (60)? ¿La fecha
  límite la escribe cartera o se calcula?
- **P-5** — ¿Algún mensaje se manda **por póliza** (todas las cuotas pendientes del cliente juntas)
  en lugar de por cuota? (El ejemplo de HDI relaciona varias pólizas.)
