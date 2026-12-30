# HU-060 — Cuotas por vencer y recordatorio de pago con valor y link de la aseguradora

|  |  |
|---|---|
| **Épica** | E13 — Cartera y seguimiento (pedidos de AMER, 06-dic) |
| **Prioridad** | Must (parte A), Should (parte B) |
| **Depende de** | HU-033 (Por cobrar), HU-026 (notificaciones), HU-038 («Para hoy»), HU-059 |
| **Tipo** | Ampliación de HU-033 CA-7/CA-9 y HU-026 |
| **Estado** | **Confirmada por AMER (29-dic) · construida (30-dic)** — salvo el envío automático por WhatsApp (P-1) |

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
  de **riesgo de cancelación**.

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
aseguradora** y, si existe, el **número de recibo de la aseguradora de esa cuota**.

### CA-4b — Número de recibo por cuota
El número de recibo **cambia cada mes** (la póliza es la misma, el recibo de facturación no).
Cada cuota tiene su campo «N.º de recibo de la aseguradora», que cartera escribe en el plan de
cuotas o en Por cobrar cuando la aseguradora lo genera.

### CA-5 — Dos plantillas
- **Recordatorio**: para cuotas por vencer (8 días antes por omisión).
- **Riesgo de cancelación**: para cuotas vencidas. La **cancelación automática** es a los **40
  días** de la fecha de pago, en todas las aseguradoras; el mensaje incluye esa fecha límite
  (vencimiento + 40 días), que **se calcula sola**.

El texto de las plantillas se edita en Configuración (con campos como `{cliente}`, `{valor}`,
`{link}`).

### CA-6 — Envío por WhatsApp (recomendado para empezar)
«Enviar por WhatsApp» abre WhatsApp (web o del celular) **con el chat del cliente y el mensaje ya
escrito**; cartera sólo pulsa enviar. No necesita contratar nada. Queda en la bitácora de cobro una
gestión «Recordatorio enviado por WhatsApp».

### CA-7 — Envío automático (fase posterior)
El envío automático 8 días antes funciona hoy **por correo** (HU-033 CA-9, al encenderlo), y se
amplía con el valor y el link. AMER lo quiere **sobre todo para Cumplimiento y RC**: el correo
automático se enciende por ramo (encendido para Cumplimiento y Responsabilidad Civil, apagado para
los demás). El envío **automático por WhatsApp** exige la API de WhatsApp
Business (Meta), con costo por mensaje y plantillas aprobadas por Meta: queda para una HU
posterior si AMER lo decide (P-1).

### CA-8 — Un mensaje con varias pólizas o vehículos
**CUANDO** el cliente tiene una **colectiva** o **2 o 3 vehículos** con cuotas por vencer
**ENTONCES** «Enviar recordatorio del cliente» arma **un solo mensaje** con la placa de cada vehículo
y su valor. **CUANDO** tiene **varias pólizas**, el mensaje lleva la **relación de pólizas** (número,
ramo, valor y fecha de cada una) y el total.

### CA-9 — Sin link
Si la aseguradora no tiene link de pago, el mensaje no lo incluye y la pantalla avisa «La
aseguradora no tiene link de pago configurado».

## Reglas de negocio

- RN-1 — Sólo se envían recordatorios a clientes que autorizaron avisos de cobro (HU-026).
- RN-2 — Un recordatorio por cuota y plantilla; volver a enviarlo pide confirmación.
- RN-3 — El valor es el saldo de la cuota al peso (HU-058).

## Datos y API (construido)

- `GET /api/cobros/por-cobrar?proximos=10`: las cuotas con saldo que vencen de hoy a hoy + 10
  (1 a 60 días). Cada fila trae además `numero_recibo_aseguradora`, `placas`, `link_pago` y
  `ultimo_recordatorio`.
- `GET /api/dashboard/resumen` → `para_hoy.cuotas_por_vencer` (`cuotas`, `saldo`, `dias`).
- `Cuota.numero_recibo_aseguradora` (opcional). `PATCH /api/cobros/cuotas/{id}/recibo`.
- `PlantillaCobro` (recordatorio, riesgo de cancelación, varias pólizas): la base guarda sólo las
  editadas; las demás usan el texto de fábrica. `GET /api/cobros/plantillas`,
  `PUT|DELETE /api/cobros/plantillas/{clave}` (DELETE vuelve al texto de fábrica). Campos:
  `{cliente}`, `{asesor}`, `{agencia}`, `{poliza}`, `{ramo}`, `{aseguradora}`, `{placa}`,
  `{cuota}`, `{valor}`, `{fecha}`, `{recibo}`, `{link}`, `{fecha_cancelacion}` (sólo riesgo de
  cancelación) y, en varias pólizas, `{polizas}` y `{total}`. Una línea cuyo campo queda vacío
  (sin link, sin recibo, sin placa) se quita del mensaje.
- `GET /api/cobros/cuotas/{id}/recordatorio?plantilla=…` y
  `GET /api/cobros/clientes/{id}/recordatorio` → `{plantilla, texto, telefono, enlace_whatsapp,
  avisos, bloqueo, enviado_en, cuotas}`. El enlace es `https://wa.me/57…?text=…`.
- `POST /api/cobros/recordatorios` (`cuotas`, `plantilla`, `confirmar`): deja un
  `RecordatorioCobro` por cuota y una gestión de cobro «Recordatorio enviado» por WhatsApp.
  409 `ya_enviado` (RN-2) y 409 `sin_autorizacion` (RN-1).
- `RamoPrincipal.aviso_cobro_por_correo` (Configuración → Ramos principales): encendido en
  Cumplimiento y Responsabilidad Civil. El correo lleva el valor, el recibo y el link.
- `DIAS_CANCELACION_AUTOMATICA = 40`; `COBROS_DIAS_PROXIMOS = 10`; `COBROS_DIAS_RECORDATORIO = 8`.
- **Encender el correo automático en el servidor:** `NOTIFICACIONES_VENTANAS_COBRO_DIAS=8` (sigue
  apagado por omisión; sólo sale en las líneas marcadas y a clientes que autorizaron los avisos).
- Si cartera cambia el plan de pago, las cuotas sin abonos se regeneran y pierden su recibo y sus
  recordatorios (son cuotas nuevas).

## Respuestas de AMER (29-dic)

- **P-1 Canal** — Empezar con el botón «Enviar por WhatsApp»; el envío automático por WhatsApp se
  contrata más adelante si se requiere. Correo automático **sí, sobre todo para Cumplimiento y RC**.
- **P-2 Días** — 10 días para el listado y 8 días antes para el recordatorio.
- **P-3 Número de recibo** — Cambia **cada mes** de facturación: es el mismo número de póliza, pero
  el recibo cambia. → Va en cada cuota. *(Supuesto: lo escribe cartera cuando la aseguradora lo
  genera.)*
- **P-4 Riesgo de cancelación** — Para todas las aseguradoras, **pasados 40 días del día de pago**
  la cancelación es automática. → La fecha se calcula (vencimiento + 40).
- **P-5 Varias pólizas** — Sí: en colectivas o con 2 o 3 vehículos se pone la placa de cada uno;
  con varias pólizas se envía una relación de pólizas (CA-8).
