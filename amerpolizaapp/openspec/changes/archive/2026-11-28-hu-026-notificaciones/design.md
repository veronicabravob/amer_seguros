## Context

- `Cliente` guarda `autoriza_datos` y las preferencias `notif_poliza_por_vencer`,
  `notif_cobros_por_vencer`, `notif_soat_por_vencer`, `notif_cumpleanos`,
  `notif_aviso_cancelacion`. La regla `apps.clientes.services.puede_notificar(cliente, preferencia)`
  exige autorización **y** preferencia activa (HU-009 RN-3).
- La ficha del cliente ya muestra los interruptores y el aviso "Sin autorización de datos no se
  enviarán correos automáticos"; la actividad de póliza y cliente lee la bitácora.
- HU-024 dejó el motor de acciones masivas (`apps/core/lotes.py`).
- No hay cola de tareas ni módulo de cobros (HU-029).

## Goals / Non-Goals

**Goals**
- Aviso de vencimiento automático, idempotente, que nunca salta la autorización de datos.
- Registro verificable de cada envío y de cada fallo.

**Non-Goals**
- WhatsApp/SMS, plantillas editables, cumpleaños, SOAT, aviso de cancelación.
- Cobros por vencer reales (no hay cobros hasta HU-029).

## Decisions

### D1 — Quién dispara el proceso (decisión abierta 1)

Un comando de Django, `manage.py enviar_avisos`, que ejecuta un programador externo (cron o el
Programador de tareas de Windows) una vez al día (RN-2). Se puede correr más seguido sin riesgo:
es idempotente y además reintenta los fallidos. `POST /api/notificaciones/procesar` hace lo mismo
para el Administrador. No se introduce Celery.

Opciones: `--fecha AAAA-MM-DD` (procesar como si hoy fuera esa fecha), `--cliente ID` (sólo ese
cliente) y `--simular` (cuenta sin enviar ni registrar).

### D2 — Registro (RN-3)

`Notificacion`: tipo, canal (`correo`), origen (`automatica` / `manual`), estado (`pendiente`,
`enviada`, `fallida`, `agotada`), cliente, póliza, destinatario, asunto, cuerpo, clave, ventana,
intentos, último error, enviada en, reportada al asesor en, lote (envío manual) y las columnas de
auditoría. Además cada envío (y cada aviso agotado) escribe un evento `notificar` en la bitácora de
la póliza y del cliente: es lo que muestra su "Actividad" (CA-1).

### D3 — Hecho notificable y no duplicación (CA-3, decisión abierta 3)

`clave = "poliza_por_vencer:<póliza>:<fecha fin>:<ventana>"`, única en la base. El mismo hecho
nunca se envía dos veces, aunque el proceso corra varias veces o en paralelo (una carrera termina
en `IntegrityError`, que se cuenta como "ya registrado"). Una renovación o prórroga cambia la
fecha fin y es un hecho nuevo.

### D4 — Ventanas (CA-1)

`NOTIFICACIONES_VENTANAS_DIAS`, por defecto `(30, 7)`: el aviso sale cuando la póliza en vigor
(`estado = Vigente` y no vencida) entra en los 30 días previos al fin, y otra vez en los 7 previos.
Si el proceso no corrió a tiempo sólo se envía la ventana más cercana (con 5 días restantes, sólo
el de 7). Las pólizas vencidas, canceladas o renovadas no reciben aviso automático.

### D5 — Fallos y reintentos (CA-4)

- Un fallo del servicio de correo deja el aviso `fallida` con el error; cada corrida del proceso lo
  reintenta (`NOTIFICACIONES_MAX_REINTENTOS = 3`: hasta 4 intentos en total). Agotados los
  reintentos queda `agotada` y se reporta al asesor de la póliza: correo al asesor (si tiene) y un
  evento en la actividad ("… no entregado (motivo); se avisó al asesor").
- Sin correo o con un correo inválido no se reintenta (no puede funcionar): queda `agotada` en el
  primer intento y se reporta igual.
- Un reintento se "toma" con una actualización condicional (`fallida` → `pendiente`) para que dos
  procesos simultáneos no lo envíen dos veces.

### D6 — Contenido (decisión abierta 4)

Plantillas en código (`plantillas.py`): nombre del cliente, número de póliza, ramo, aseguradora,
fecha de fin, nombre del asesor y de la agencia, y una línea sobre la autorización. Nunca documento,
prima, comisión ni datos de terceros. Remitente `DEFAULT_FROM_EMAIL`.

### D7 — Correo y configuración (decisión abierta 2)

- Desarrollo (`dev.py`): `EMAIL_BACKEND` de consola (el correo se imprime en la terminal del API);
  se puede cambiar con `DJANGO_EMAIL_BACKEND` (p. ej. el de archivos).
- Pruebas (`test.py`): backend en memoria (`mail.outbox`).
- Producción (`prod.py`): `DJANGO_EMAIL_BACKEND` (SMTP por omisión), `DJANGO_EMAIL_HOST`,
  `DJANGO_EMAIL_PORT`, `DJANGO_EMAIL_HOST_USER`, `DJANGO_EMAIL_HOST_PASSWORD`,
  `DJANGO_EMAIL_USE_TLS`, `DJANGO_EMAIL_USE_SSL`, `DJANGO_EMAIL_TIMEOUT` y
  `DJANGO_DEFAULT_FROM_EMAIL`; además `NOTIFICACIONES_VENTANAS_DIAS` y
  `NOTIFICACIONES_MAX_REINTENTOS`. Documentadas en `prod.py` y `.env.example`; ninguna credencial
  va al repositorio.

### D8 — Envío manual desde la barra (HU-024)

`AccionMasiva("polizas", "enviar_aviso", "Enviar aviso de vencimiento",
permiso="notificaciones.enviar")`, registrada en `NotificacionesConfig.ready()`. Por póliza:
debe estar `Vigente`; el cliente debe haber autorizado datos, tener activo "póliza por vencer" y un
correo válido; si no, falla con el motivo (CA-5 de HU-024). No usa la clave del hecho (el asesor
decide reenviar), pero queda registrado como `manual` con el lote. Un fallo del servicio de correo
se informa en el resultado y no se reintenta solo.

### D9 — Permisos

Nuevas acciones en la matriz: `notificaciones.enviar` (Administrador y Asesor comercial) y
`notificaciones.procesar` (Administrador). El historial (`GET /api/notificaciones`) usa
`clientes.ver`.

### D10 — Cobros por vencer (CA-5)

No hay cobros en el sistema: `hechos_de_cobro` devuelve una lista vacía y es el punto de
extensión de HU-029. La preferencia `notif_cobros_por_vencer` ya se respeta por tipo en el proceso,
así que desactivarla no afecta el aviso de póliza (CA-5 verificable hoy con ese tipo).

## Risks / Trade-offs

- El reintento depende de que el comando vuelva a correr: con una corrida diaria, el último
  reintento sale tres días después del primer fallo. Programarlo cada hora lo acorta sin duplicar.
- Un aviso agotado por falta de correo no se reenvía en esa ventana aunque luego se registre el
  correo; la siguiente ventana sí sale.
- Una fila puede quedar en `pendiente` si el proceso se interrumpe a mitad de un reintento; se
  ve en el historial y se puede reenviar a mano desde la barra.
