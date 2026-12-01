# HU-046 — Estabilidad del backend

|  |  |
|---|---|
| **Épica** | Transversal (operación) |
| **Prioridad** | Must (reporte de AMER: el backend «se cayó de un momento a otro» y lo reiniciaron) |
| **Depende de** | HU-001 (sesión), HU-024 (acciones masivas), HU-026 (avisos), HU-033 (cuotas), HU-035/036 (giros y comisiones), HU-039/040 (importación, duplicados) |
| **Tipo** | Corrección técnica: tiempos límite, memoria, chequeo de salud y registro |
| **Cambio OpenSpec** | `hu-046-estabilidad-backend` (capacidad `estabilidad-backend`) |

## Historia

**Como** persona de la agencia
**quiero** que el sistema siga respondiendo aunque la base de datos, el correo o S3 se demoren
**para** no quedarme sin la aplicación en medio del día, y que si algo falla quede rastro de qué fue.

## Contexto

Producción corre en Docker: un proceso waitress con 8 hilos detrás de nginx, PostgreSQL en el host,
S3 opcional y SMTP. Si los 8 hilos se quedan esperando algo que no responde, el API deja de atender
aunque el proceso siga vivo; si la memoria se agota, el kernel lo mata. No había registros de la
caída. Una auditoría del código encontró estas causas probables; todas se verificaron en el código:

| # | Hallazgo | ¿Se confirmó? |
|---|---|---|
| 1 | PostgreSQL sin tiempos límite (conexión, sentencia, candado, transacción inactiva) ni chequeo de conexión | Sí: `bd.py` no fijaba `OPTIONS` ni `CONN_HEALTH_CHECKS` |
| 2 | Correo síncrono en peticiones | Sí: `procesar` enviaba y reintentaba todo dentro de la petición (20 s por operación SMTP, sin tope) y `enviar_aviso` enviaba dentro del `transaction.atomic()` del registro |
| 3 | Vigencias absurdas generan miles de cuotas | Sí: `clean()` sólo exigía fin > inicio; `numero_de_cuotas` no tenía tope; la importación aceptaba cualquier año |
| 4 | S3 sin tiempos límite | Sí: sin `AWS_S3_CLIENT_CONFIG` (botocore: 60 s por lectura y reintentos) |
| 5 | Argon2 de ~100 MiB por intento | Sí: Django 5.2 usa `memory_cost=102400` KiB y `parallelism=8`; 8 ingresos a la vez ≈ 800 MiB |
| 6 | Sin chequeo de salud | Sí: ni endpoint, ni `HEALTHCHECK`, ni healthcheck en compose |
| 7a | `GET /api/polizas/{id}/cobros` → `cuotas.asegurar` sin bloqueo | Sí (las rutas de escritura ya bloqueaban la póliza; la de lectura no) |
| 7b | Consecutivos globales de giros y pagos de comisión con `Max + 1` | Sí: bloqueaban la aseguradora, no la serie global. Los recibos de caja **no** tienen el problema: su consecutivo es por sede y bloquean la sede |
| 7c | `posibles-duplicados` carga toda la tabla | Sí |
| 8 | Errores 500 sin traza en el registro | **En parte no aplica**: los 500 del API ya salían con traza (`config.api.error_interno` con `logger.exception`, y `django.request` heredaba el manejador de `django`). Se dejó explícito y se agregó el registro de peticiones lentas |

## Criterios de aceptación

### CA-1 — Base de datos con tiempos límite
**CUANDO** el API se conecta a PostgreSQL
**ENTONCES** usa `connect_timeout` 5 s, keepalives 30/10/3, `statement_timeout` 30 s, `lock_timeout`
10 s, `idle_in_transaction_session_timeout` 60 s y `CONN_HEALTH_CHECKS`; cada valor se cambia por
variable (`DJANGO_DB_CONNECT_TIMEOUT`, `DJANGO_DB_KEEPALIVES_*`, `DJANGO_DB_STATEMENT_TIMEOUT`,
`DJANGO_DB_LOCK_TIMEOUT`, `DJANGO_DB_IDLE_TX_TIMEOUT`; `0` desactiva, vacía = por omisión) y lo
que traiga `DATABASE_URL` manda.

### CA-2 — El correo no retiene la petición ni la transacción
**CUANDO** se envían avisos (proceso diario, «Ejecutar proceso» o la acción masiva)
**ENTONCES** ningún envío ocurre dentro de una transacción, se usa una sola conexión por proceso o
lote, tras 3 fallos seguidos se deja de intentar, cada operación SMTP espera como mucho 10 s y
`POST /api/notificaciones/procesar` intenta como mucho 25 envíos (`pendientes` dice cuántos quedan
para el comando programado).

### CA-3 — Vigencias razonables
**CUANDO** una póliza trae un año fuera de 2000–2100 o una vigencia de más de 10 años
**ENTONCES** el alta y la edición responden 422 con el motivo, la importación rechaza esa fila con
el motivo y sigue con las demás, y ningún plan pasa de 120 cuotas.

### CA-4 — S3 con tiempos límite
**CUANDO** S3 no responde
**ENTONCES** la petición falla a los 5 s (conexión) o 20 s (lectura), con 2 intentos en total.

### CA-5 — Ingreso sin picos de memoria
**CUANDO** alguien inicia sesión
**ENTONCES** la contraseña se verifica con Argon2id de 19 MiB (t=2, p=1); una contraseña guardada con
los parámetros anteriores entra y queda guardada con los nuevos.

### CA-6 — Chequeo de salud
**CUANDO** Docker (o un monitor) llama `GET /api/salud`
**ENTONCES** responde `200 {"estado": "ok"}` si la base contesta y `503` si no, sin sesión ni datos;
la imagen tiene `HEALTHCHECK`, compose limita la memoria del API (1 GiB), rota los registros y `web`
espera a que `api` esté sano. `DEPLOY.md` explica cómo reiniciar un contenedor `unhealthy` (Docker
no lo hace solo) y cómo sacar los registros.

### CA-7 — Sin choques por concurrencia
**CUANDO** dos giros o dos pagos de comisión se registran a la vez, o dos pestañas abren los cobros
de una póliza anterior a HU-033
**ENTONCES** cada registro recibe su propio consecutivo y las cuotas se crean una sola vez; el aviso
de posibles duplicados filtra en la base de datos.

### CA-8 — Registro útil
**CUANDO** hay un error 500 o una petición tarda más de 5 s
**ENTONCES** queda en la consola (`docker compose logs api`) con la traza, o con método, ruta
declarada, estado y duración, sin datos de clientes.

## Valores elegidos

| Qué | Valor | Por qué |
|---|---|---|
| `statement_timeout` | 30 s | Con unos cientos de clientes y pólizas, ninguna consulta de pantalla debería acercarse; 30 s sólo corta lo patológico (no se midió contra la base real: si el registro muestra cortes legítimos, subirlo por variable) |
| `lock_timeout` | 10 s | Un candado de más de 10 s es otra petición colgada |
| `idle_in_transaction_session_timeout` | 60 s | Ninguna transacción de la app espera a un humano ni a un servicio externo |
| `EMAIL_TIMEOUT` | 10 s | Un SMTP sano responde en milisegundos |
| Tope de envíos por petición | 25 | 25 × 10 s en el peor caso, pero el corte tras 3 fallos lo deja en ~30 s |
| S3 | 5 s / 20 s / 2 intentos | Un adjunto de 10 MB sube en segundos |
| Argon2 | 19 MiB, t=2, p=1 | Mínimo de OWASP; 8 ingresos a la vez ≈ 150 MiB |
| Memoria del API | 1 GiB (`API_MEM_LIMIT`) | Django + openpyxl con un Excel grande caben de sobra |
| waitress | 8 hilos, `--channel-timeout=60` | Cierra conexiones inactivas; no corta peticiones en curso |
| nginx | `proxy_connect_timeout 5s`, `proxy_read_timeout 120s` | 120 s cubre la exportación síncrona más grande (5000 filas) |
| Vigencia máxima | 10 años; años 2000–2100 | Ver dudas |
| Petición lenta | 5 s | |

## Notas de diseño

- Detalle en `openspec/changes/archive/2026-11-30-hu-046-estabilidad-backend/design.md`.
- `GET /api/salud` es una vista Django simple, no de Ninja: no es parte del contrato del API ni
  exige permiso.
- Un aviso manual cuyo envío falla queda registrado como «Fallida sin más reintentos» (antes se
  revertía): el resultado del lote es el mismo, pero el historial muestra el intento (RN-3 de
  HU-026). El proceso diario no lo reintenta: lo decide quien lo pidió.
- Nueva tabla `core_contador` (migración `core/0006_contador`). En `polizas` no hay migraciones: sólo
  cambió `Poliza.clean()`.

## Qué tiene que hacer AMER en el servidor

1. Actualizar el código y **reconstruir**: `docker compose -f docker-compose.yml -f docker-compose.db.yml up -d --build`
   (sin `-v`). La migración `core/0006` corre sola al arrancar.
2. Nada obligatorio en `.env`: todos los valores tienen omisión. Opcionales: `DJANGO_DB_*_TIMEOUT`,
   `DJANGO_EMAIL_TIMEOUT`, `API_MEM_LIMIT`, `NOTIFICACIONES_LIMITE_POR_PETICION`,
   `AWS_S3_*_TIMEOUT`, `AMER_PETICION_LENTA_SEGUNDOS`. Si `.env` fija `DJANGO_EMAIL_TIMEOUT=20`,
   bajarlo a 10.
3. Elegir cómo reiniciar el API si queda `unhealthy`: contenedor autoheal o cron (`DEPLOY.md` §6.3).
4. Si vuelve a caerse, **antes de reiniciar**, guardar `docker compose logs --since 48h --timestamps api`
   y `docker inspect ... State.OOMKilled` (`DEPLOY.md` §6.4).
5. Comandos largos dentro del contenedor (importaciones): con `-e DJANGO_DB_STATEMENT_TIMEOUT=0`.

## Dudas abiertas

- **Vigencia máxima**: se eligió 10 años (no 5) por las pólizas de cumplimiento con amparo de
  estabilidad de obra (contrato + 5 años). Si AMER confirma que nunca pasan de 5, se baja
  `vigencia.ANIOS_MAXIMOS_VIGENCIA`.
- **Pólizas anteriores a 2000** en el histórico: hoy se rechazarían en la importación. Si existen,
  se baja `ANIO_MINIMO`.
- **Autoheal**: montar el socket de Docker da control total del host al contenedor; si AMER no lo
  acepta, usar el cron.
- La caída original sigue sin causa confirmada (no hay registros). Con este cambio, la próxima deja
  rastro: 500 con traza, peticiones lentas, `statement timeout`, `OOMKilled`.

## Verificación

- Pruebas unitarias nuevas: `test_hu046_*.py` en `core`, `usuarios`, `polizas`, `notificaciones`,
  `clientes` e `importacion`.
- Suite completa en SQLite y la parte de base de datos contra PostgreSQL 16 local (`test_pg`).
