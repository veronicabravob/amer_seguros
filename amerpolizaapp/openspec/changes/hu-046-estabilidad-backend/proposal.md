# HU-046 — Estabilidad del backend

## Why

El 30-nov el API de producción (Docker: un waitress de 8 hilos detrás de nginx, PostgreSQL en el
host, S3 opcional, SMTP) «se cayó de un momento a otro» y hubo que reiniciarlo, sin registros que
expliquen la causa. Una auditoría del código encontró, y se confirmaron, varias formas de dejar
colgados los 8 hilos o de agotar la memoria:

- PostgreSQL sin tiempos límite (conexión, sentencia, candado, transacción inactiva) ni chequeo de
  la conexión persistente.
- Correo síncrono: `POST /api/notificaciones/procesar` enviaba y reintentaba todo en la petición
  (20 s por operación SMTP) y la acción masiva `enviar_aviso` enviaba dentro de `transaction.atomic`.
- Una vigencia con un año mal digitado generaba miles de cuotas en una petición.
- S3 sin tiempos límite (botocore espera 60 s por lectura y reintenta).
- Argon2 con los parámetros de Django 5.2: ~100 MiB por inicio de sesión (8 a la vez ≈ 800 MiB).
- Sin chequeo de salud ni registro de peticiones lentas.
- Menores: `asegurar` cuotas sin bloqueo, consecutivos globales de giros y pagos de comisión con
  `Max + 1` bajo un candado que no los protege, y `posibles-duplicados` cargando toda la tabla.

## What Changes

- Tiempos límite de PostgreSQL por omisión y configurables (`DJANGO_DB_*`), combinables con
  `DATABASE_URL`, y `CONN_HEALTH_CHECKS`. `migrate` corre con `statement_timeout=0`.
- El correo nunca sale dentro de una transacción; una conexión por proceso o lote; corte tras 3
  fallos seguidos; tope de 25 envíos por `POST /api/notificaciones/procesar` (el resto queda en
  `pendientes` para el comando). `EMAIL_TIMEOUT` por omisión 10 s.
- El motor de acciones masivas admite trabajo después de confirmar la transacción del registro y
  un contexto para todo el lote.
- Vigencia: años entre 2000 y 2100 y como máximo 10 años (modelo, esquema de entrada e
  importación); plan de cuotas con tope de 120.
- S3 con `connect_timeout` 5 s, `read_timeout` 20 s y 2 intentos.
- Hasher `Argon2Owasp` (19 MiB, t=2, p=1) primero; los hashes viejos entran y se actualizan.
- `GET /api/salud` sin sesión (200/503), `HEALTHCHECK` en la imagen; healthcheck, límite de memoria
  y rotación de registros en `docker-compose.yml`; `web` espera a que `api` esté sano.
- Registro: `django.request` explícito a consola y `amer.peticiones` para peticiones de más de 5 s.
- `asegurar` con `select_for_update` sobre la póliza; consecutivos con una fila `Contador`
  bloqueada; `posibles-duplicados` prefiltrado en SQL.

## Capabilities

### New Capabilities
- `estabilidad-backend`: tiempos límite, envío de correo acotado, límites de vigencia, chequeo de
  salud, registro y concurrencia de consecutivos.

### Modified Capabilities
<!-- Ninguna: los requisitos nuevos se agrupan en la capacidad nueva. -->

## Impact

- `api/config/settings/{base,bd,prod}.py`, `config/urls.py`, `config/chequeo_salud.py`.
- `apps/core`: `middleware.py`, `salud.py`, `lotes.py`, `consecutivos.py`, modelo `Contador`
  (migración `core/0006_contador`).
- `apps/notificaciones`: `services.py`, `api.py`, `apps.py`, comando `enviar_avisos`.
- `apps/polizas`: `vigencia.py`, `cuotas.py`, `schemas.py`, `models.py` (sólo `clean()`; sin
  migraciones).
- `apps/importacion`: `polizas.py`, `cartera.py`. `apps/cobros`: `giros.py`, `comisiones.py`.
  `apps/clientes/services.py`. `apps/usuarios/hashers.py`.
- `api/Dockerfile`, `app/nginx.conf`, `docker-compose.yml`, `DEPLOY.md`, `docs/despliegue.md`,
  `api/.env.example`.
- Respuesta de `POST /api/notificaciones/procesar`: campo nuevo `pendientes` (aditivo; la SPA no
  llama a este endpoint).
