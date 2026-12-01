# Despliegue en producción

Guía para poner AMER Pólizas en un servidor: PostgreSQL 16, el API Django servido con
**waitress**, la SPA ya compilada y un proxy inverso con TLS delante de ambos, bajo **un solo
dominio**. Ningún valor real (claves, contraseñas, dominios) va en este documento ni en el
repositorio.

```
navegador ──HTTPS──► proxy inverso (nginx, Caddy o IIS) ── TLS termina aquí
                       ├─ /api/*  ──HTTP──► waitress 127.0.0.1:8000 (Django, config.settings.prod)
                       └─ /*      ──► archivos de app/dist (index.html como respaldo de rutas)
```

## 1. Requisitos

- Python 3.12 y [uv](https://docs.astral.sh/uv/).
- PostgreSQL 16 (servidor propio o administrado).
- Node.js 20+ sólo para **compilar** la SPA (puede hacerse en otra máquina o en CI).
- Un proxy inverso con certificado TLS para el dominio.
- Un buzón SMTP para los avisos al cliente (HU-026).

## 2. Variables de entorno

Django no lee archivos `.env`: las variables se definen en el servicio (systemd, el Programador
de tareas, NSSM, el orquestador de contenedores…). La plantilla comentada está en
`api/.env.example`.

| Variable | Obligatoria | Descripción |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | sí | `config.settings.prod`. `manage.py` usa `dev` si falta: **defínela siempre** al correr comandos en el servidor. El servidor WSGI (`config.wsgi`) ya usa `prod` por omisión. |
| `DJANGO_SECRET_KEY` | sí | ≥ 32 bytes; firma también el JWT de la sesión. Genérala con `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Cambiarla cierra todas las sesiones. |
| `DJANGO_ALLOWED_HOSTS` | sí | Dominio(s) públicos separados por coma, p. ej. `polizas.ejemplo.com`. |
| `DATABASE_URL` | sí\* | `postgres://USUARIO:CLAVE@HOST:5432/NOMBRE`. Caracteres especiales de la clave codificados con `%xx` (`@` → `%40`). Parámetros como `?sslmode=require` pasan al controlador. |
| `DJANGO_DB_ENGINE`, `DJANGO_DB_NAME`, `DJANGO_DB_USER`, `DJANGO_DB_PASSWORD`, `DJANGO_DB_HOST`, `DJANGO_DB_PORT` | sí\* | Alternativa a `DATABASE_URL` (que tiene prioridad). Motor: `django.db.backends.postgresql`. |
| `DJANGO_DB_CONN_MAX_AGE` | no | Segundos que se reutiliza una conexión (60). |
| `DJANGO_DB_CONNECT_TIMEOUT`, `DJANGO_DB_STATEMENT_TIMEOUT`, `DJANGO_DB_LOCK_TIMEOUT`, `DJANGO_DB_IDLE_TX_TIMEOUT` | no | HU-046: `5` s, `30s`, `10s` y `60s`. `0` desactiva los tres últimos (comandos largos). También `DJANGO_DB_KEEPALIVES_IDLE`/`_INTERVAL`/`_COUNT` (30, 10, 3). Ver sección 17. |
| `AWS_S3_CONNECT_TIMEOUT`, `AWS_S3_READ_TIMEOUT`, `AWS_S3_MAX_INTENTOS` | no | HU-046: 5 s, 20 s y 2 intentos. |
| `AMER_PETICION_LENTA_SEGUNDOS` | no | HU-046: peticiones más lentas (5 s) quedan en el registro. |
| `AMER_MEDIA_ROOT` | sí | Carpeta de los archivos del expediente (HU-028), fuera del código y con respaldo. |
| `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_PORT`, `DJANGO_EMAIL_HOST_USER`, `DJANGO_EMAIL_HOST_PASSWORD` | sí | Servidor SMTP (puerto 587 por omisión). |
| `DJANGO_EMAIL_USE_TLS` / `DJANGO_EMAIL_USE_SSL` | no | STARTTLS (1, por omisión) o TLS implícito, puerto 465 (`USE_SSL=1` y `USE_TLS=0`). |
| `DJANGO_EMAIL_TIMEOUT` | no | Segundos (10, HU-046). |
| `DJANGO_DEFAULT_FROM_EMAIL` | sí | Remitente, p. ej. `AMER Seguros <avisos@ejemplo.com>`; debe estar autorizado en el SMTP (SPF/DKIM). |
| `DJANGO_EMAIL_BACKEND` | no | SMTP por omisión. |
| `NOTIFICACIONES_VENTANAS_DIAS`, `NOTIFICACIONES_MAX_REINTENTOS` | no | `30,7` y `3`. |
| `NOTIFICACIONES_LIMITE_POR_PETICION` | no | HU-046: envíos como máximo por `POST /api/notificaciones/procesar` (25); el resto lo hace `enviar_avisos`. |
| `AMER_AGENCIA_RESPONSABLE_IVA` | no | `1` (por omisión) o `0` (HU-015). |
| `DJANGO_HSTS_PRELOAD` | no | `1` por omisión; `0` quita la directiva `preload` de HSTS. |
| `DJANGO_LOG_LEVEL` | no | `INFO`. El registro sale por la consola (stderr) del proceso. |

\* Una de las dos formas. Sin ninguna, `prod` usaría SQLite (`api/db.sqlite3`): no es lo
previsto para producción.

**Nunca** en producción: `AMER_PERMITIR_SEED` (carga datos de demostración con contraseñas
conocidas), `AMER_DB`, `AMER_VENTANA_BLOQUEO_SEGUNDOS`, `EMAIL_FILE_PATH`.

## 3. Base de datos y usuario

Como superusuario de PostgreSQL (`psql -U postgres`), con una contraseña generada aparte:

```sql
CREATE ROLE amer_app LOGIN PASSWORD '<clave-generada>';
CREATE DATABASE amer OWNER amer_app ENCODING 'UTF8' TEMPLATE template0
       LC_COLLATE 'es_CO.UTF-8' LC_CTYPE 'es_CO.UTF-8';   -- en Windows: 'Spanish_Colombia.1252'
REVOKE ALL ON DATABASE amer FROM PUBLIC;
```

- La aplicación no necesita extensiones (`unaccent`, `pg_trgm`…): la búsqueda sin acentos usa
  columnas normalizadas que se llenan desde Python.
- El usuario de la aplicación es dueño de la base para poder aplicar migraciones. Si se prefiere
  separar, migra con un usuario dueño y deja a `amer_app` con `SELECT/INSERT/UPDATE/DELETE`.
- La zona horaria del servidor da igual: Django guarda en UTC y presenta en `America/Bogota`.

## 4. Código y dependencias

```bash
git clone <repositorio> /srv/amer && cd /srv/amer/amerpolizaapp/api
uv sync --frozen --no-dev        # incluye psycopg[binary] y waitress
```

## 5. Migraciones

```bash
export DJANGO_SETTINGS_MODULE=config.settings.prod   # y el resto de variables
DJANGO_DB_STATEMENT_TIMEOUT=0 uv run python manage.py migrate --noinput
uv run python manage.py check --deploy --fail-level WARNING
```

`DJANGO_DB_STATEMENT_TIMEOUT=0` quita, sólo para ese comando, el límite de 30 s por sentencia
(HU-046): una migración de datos puede tardar más. Igual con `importar_excel` y demás comandos
largos.

Se corre `migrate` en cada actualización, **antes** de reiniciar el servidor de aplicaciones.
`check --deploy` debe terminar sin avisos.

## 6. Primer Administrador

Con el comando estándar `createsuperuser` (el gestor de usuarios le asigna el rol
**Administrador** y el estado **Activo**):

```bash
uv run python manage.py createsuperuser --correo admin@ejemplo.com --nombre "Nombre Apellido"
```

Pide la contraseña dos veces y la valida (mínimo 8 caracteres, letras y números). Sin terminal
interactiva: `DJANGO_SUPERUSER_PASSWORD=… manage.py createsuperuser --noinput --correo … --nombre …`
(en ese modo Django **no** valida la contraseña; borra la variable después).

Luego, desde la aplicación: crea las sedes, asigna la sede a ese Administrador
(Configuración → Usuarios) y crea las demás cuentas. **No** corras `seed` en producción.

## 7. Archivos estáticos (`collectstatic`)

No hace falta: el API no publica el admin de Django y en producción `/api/docs` está apagado,
así que Django no sirve archivos estáticos. Los estáticos son los de la SPA (`app/dist`).

## 8. Compilar la SPA

```bash
cd amerpolizaapp/app
npm ci
npm run build          # deja la SPA en app/dist/
```

`VITE_API_URL` no se define: la SPA llama a `/api` en su mismo origen. Copia `app/dist/` al
servidor (p. ej. `/srv/amer/www`).

## 9. Servidor de aplicaciones: waitress

[waitress](https://docs.pylonsproject.org/projects/waitress/) es WSGI en Python puro: funciona
igual en Linux y en Windows, así que no condiciona el hosting. Escucha **sólo en 127.0.0.1**;
el proxy es el único que le habla.

```bash
cd /srv/amer/amerpolizaapp/api
uv run waitress-serve --listen=127.0.0.1:8000 --threads=8 --channel-timeout=60 \
  --trusted-proxy=127.0.0.1 --trusted-proxy-count=1 \
  --trusted-proxy-headers="x-forwarded-for x-forwarded-proto" \
  config.wsgi:application
```

- `--trusted-proxy*`: waitress toma la IP real del cliente de `X-Forwarded-For` (queda en el
  registro de intentos de ingreso, HU-001) y el esquema de `X-Forwarded-Proto`.
- Linux: un servicio systemd con `Restart=always`, `User=amer` y las variables en
  `EnvironmentFile=/etc/amer/api.env` (permisos 600).
- Windows: un servicio con [NSSM](https://nssm.cc/) o una tarea "al iniciar el sistema" del
  Programador de tareas; las variables, en el entorno del servicio.
- Alternativa en Linux: `gunicorn` (no viene en las dependencias; no corre en Windows).

## 10. Proxy inverso con TLS (mismo dominio)

La cookie de sesión es `HttpOnly; Secure; SameSite=Lax` y el API no habilita CORS: **la SPA y el
API tienen que estar en el mismo dominio**. Requisitos del proxy:

1. Termina TLS y redirige HTTP → HTTPS.
2. Envía `Host` original, `X-Forwarded-Proto: https` y `X-Forwarded-For`. Sin
   `X-Forwarded-Proto` Django responde 301 a `https://…` en bucle.
3. `/api/` → `http://127.0.0.1:8000` (sin reescribir la ruta).
4. Todo lo demás → `app/dist`, con `index.html` como respaldo para las rutas de la SPA.
5. Límite de cuerpo por encima de los 10 MB de un adjunto (HU-028), p. ej. 25 MB, para que
   sea el API quien responda el error de tamaño con su mensaje.

Ejemplo con nginx:

```nginx
server {
    listen 80;
    server_name polizas.ejemplo.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name polizas.ejemplo.com;
    ssl_certificate     /etc/letsencrypt/live/polizas.ejemplo.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/polizas.ejemplo.com/privkey.pem;

    client_max_body_size 25m;

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 120s;      # exportaciones grandes (HU-025)
    }

    location / {
        root /srv/amer/www;
        try_files $uri /index.html;
    }

    location /assets/ {
        root /srv/amer/www;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
```

Django ya envía HSTS (1 año, subdominios, `preload`), `X-Frame-Options: DENY`,
`nosniff` y `Referrer-Policy: same-origin`. La directiva `preload` no inscribe el dominio en la
lista de precarga de los navegadores: eso se pide a mano en hstspreload.org y cuesta revertirlo;
si algún subdominio aún no tiene HTTPS, define `DJANGO_HSTS_PRELOAD=0`.

## 11. Archivos del expediente (`AMER_MEDIA_ROOT`)

- Carpeta fuera del código, p. ej. `/var/lib/amer/media` o `D:\amer\media`, con escritura sólo
  para el usuario del servicio.
- No se publica en el proxy: los archivos sólo se leen por `GET /api/archivos/{id}/descarga`,
  que exige sesión.
- Se respalda **junto con la base** (los registros apuntan a los archivos y viceversa).

## 12. Correo (SMTP)

Configura las variables `DJANGO_EMAIL_*` del punto 2 con el proveedor elegido (Microsoft 365,
Google Workspace, Amazon SES, SendGrid…). Comprobación sin enviar a clientes:

```bash
uv run python manage.py sendtestemail tu-correo@ejemplo.com
uv run python manage.py enviar_avisos --simular
```

## 13. Avisos diarios (`enviar_avisos`)

Una vez al día (es idempotente y reintenta los fallidos, así que correrlo de más no duplica).

Linux, cron del usuario del servicio:

```cron
0 7 * * *  cd /srv/amer/amerpolizaapp/api && set -a && . /etc/amer/api.env && set +a && /usr/local/bin/uv run python manage.py enviar_avisos >> /var/log/amer/avisos.log 2>&1
```

Windows, Programador de tareas (las variables, definidas a nivel de sistema o en un `.cmd` que
la tarea ejecute):

```bat
schtasks /Create /SC DAILY /ST 07:00 /TN "AMER avisos" /RU amer-svc ^
  /TR "cmd /c cd /d C:\amer\amerpolizaapp\api && uv run python manage.py enviar_avisos >> C:\amer\logs\avisos.log 2>&1"
```

Conviene programar también, semanalmente, `manage.py purgar_sesiones` (borra sesiones vencidas
hace más de 30 días).

## 14. Respaldos

Base de datos, diario, con retención (p. ej. 30 días) y copia fuera del servidor:

```bash
pg_dump --format=custom --file=/respaldos/amer-$(date +%F).dump "$DATABASE_URL"
```

Archivos del expediente, en la misma ventana:

```bash
tar -czf /respaldos/amer-media-$(date +%F).tar.gz -C /var/lib/amer media
```

En Windows: `pg_dump.exe` con la misma sintaxis y `robocopy D:\amer\media <destino> /MIR` o
la herramienta de respaldo del hosting.

Restauración (prueba al menos una vez antes de salir a producción):

```bash
createdb -O amer_app amer_restaurada
pg_restore --no-owner --role=amer_app -d amer_restaurada amer-AAAA-MM-DD.dump
```

Los respaldos contienen datos personales de clientes: cifrados y con acceso restringido
(ver `docs/DATOS.md`).

## 15. Actualizar a una versión nueva

1. Respaldo de base y media.
2. `git pull` (o desplegar el artefacto) y `uv sync --frozen --no-dev`.
3. `manage.py migrate --noinput` y `manage.py check --deploy --fail-level WARNING`.
4. Compilar y copiar la SPA nueva.
5. Reiniciar waitress.

## 16. Pruebas contra PostgreSQL

La suite por defecto usa SQLite en memoria. Para correrla contra PostgreSQL (el usuario necesita
`CREATEDB`; Django crea y borra `test_<nombre>`):

```bash
cd amerpolizaapp/api
export DATABASE_URL=postgres://amer:<clave>@127.0.0.1:5432/amer
uv run pytest --ds=config.settings.test_pg
```

Opcional: `AMER_TEST_PG_PLANTILLA=<base plantilla>` crea la base de pruebas desde una plantilla
con la intercalación de producción (p. ej. `es_CO.UTF-8`) en lugar de `template1`.

## 17. Estabilidad (HU-046)

Tras una caída del API en producción se acotó todo lo que podía dejar colgado un hilo de waitress
(son 8: con 8 colgados el API deja de responder aunque el proceso siga vivo):

- **Base de datos**: `connect_timeout` 5 s, keepalives TCP, `statement_timeout` 30 s,
  `lock_timeout` 10 s, `idle_in_transaction_session_timeout` 60 s y `CONN_HEALTH_CHECKS`.
  Comandos largos: `DJANGO_DB_STATEMENT_TIMEOUT=0 uv run python manage.py <comando>`.
- **Correo**: 10 s por operación SMTP, nunca dentro de una transacción, una conexión por lote y
  como mucho 25 envíos por `POST /api/notificaciones/procesar`.
- **S3**: 5 s para conectar, 20 s para leer, 2 intentos.
- **Contraseñas**: Argon2id con 19 MiB por verificación (antes ~100 MiB).
- **Chequeo de salud**: `GET /api/salud` (sin sesión) responde `200 {"estado": "ok"}` o `503`.
  Úsalo en el monitor del servidor o en el balanceador. Con Docker, ver `DEPLOY.md` en la raíz.
- **Registro**: los 500 salen con su traza (`django.request`, `config.api`); las peticiones de
  más de 5 s, con la ruta declarada y la duración (`amer.peticiones`), sin datos personales.
- `--channel-timeout=60` de waitress cierra conexiones inactivas; no corta una petición en curso.
