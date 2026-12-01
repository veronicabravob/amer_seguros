# Despliegue con Docker y almacenamiento en S3

Guía para levantar AMER Pólizas (API Django + SPA nginx) con Docker Compose y conectar los
adjuntos del expediente a un bucket de Amazon S3.

## 1. Requisitos

- Docker y Docker Compose.
- Un bucket S3 privado y un usuario IAM (sección 4).
- PostgreSQL: se levanta en un contenedor con `docker-compose.db.yml` (incluye respaldos
  diarios). Sin ese archivo, la API intenta conectarse a un PostgreSQL instalado en el host
  (`host.docker.internal`) y falla con `Connection refused` si no existe.

## 2. Recrear el proyecto completo

Desde la raíz del repositorio (API + SPA + PostgreSQL en contenedor):

```bash
docker compose -f docker-compose.yml -f docker-compose.db.yml down
docker compose -f docker-compose.yml -f docker-compose.db.yml up -d --build --force-recreate
```

Verificar (`db` debe estar `healthy` y `api` en `Up`):

```bash
docker compose -f docker-compose.yml -f docker-compose.db.yml ps
docker compose -f docker-compose.yml -f docker-compose.db.yml logs -f api
```

La aplicación queda en `http://localhost:8080` (puerto configurable con `WEB_PORT`).

> **Advertencia:** no agregar `-v` a `down`. Eso elimina los volúmenes `pgdata` (base de datos),
> `backups` y `media`. Los datos de la base y los respaldos se perderían.

Siempre se deben pasar **ambos** archivos `-f`. Si se omite `docker-compose.db.yml`, la API deja
de apuntar al contenedor `db`.

## 3. Variables de entorno (`.env`)

Crear un archivo `.env` en la raíz (ignorado por Git, nunca se sube al repositorio):

```env
# Obligatorias
DJANGO_SECRET_KEY=<cadena aleatoria de 32+ bytes>
DJANGO_DB_PASSWORD=<contraseña de PostgreSQL>
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,<IP o dominio del servidor>

# Opcionales (valores por defecto)
DJANGO_DB_NAME=poliza_bd
DJANGO_DB_USER=postgres
DJANGO_DB_PORT=5432
WEB_PORT=8080

# Estabilidad (HU-046). Vacías = valores por omisión; ver la sección 6.
# DJANGO_DB_STATEMENT_TIMEOUT=30s
# DJANGO_DB_LOCK_TIMEOUT=10s
# DJANGO_DB_IDLE_TX_TIMEOUT=60s
# DJANGO_EMAIL_TIMEOUT=10
# API_MEM_LIMIT=1g

# S3 (si AWS_STORAGE_BUCKET_NAME está vacío se usa el volumen local)
AWS_STORAGE_BUCKET_NAME=amerseguros
AWS_S3_REGION_NAME=us-east-2
AWS_ACCESS_KEY_ID=<access key del usuario IAM>
AWS_SECRET_ACCESS_KEY=<secret del usuario IAM>
```

Para generar `DJANGO_SECRET_KEY`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Si el servidor corre en EC2, es preferible un rol IAM: se dejan vacías las dos claves y boto3
usa la cadena de credenciales del servidor.

## 4. Configuración de S3

La configuración vive en `amerpolizaapp/api/config/settings/prod.py` y se activa solo cuando
`AWS_STORAGE_BUCKET_NAME` está definido.

### 4.1 Bucket

1. Crear el bucket (región `us-east-2`, nombre `amerseguros`).
2. En **Permisos → Bloquear acceso público**, dejar todo activado. El bucket es privado.
3. No se necesitan *Puntos de acceso*.

### 4.2 Política IAM de permisos

IAM → Políticas → Crear política → pestaña JSON. Nombre sugerido: `amer-api-s3`.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:PutObject", "s3:GetObject", "s3:DeleteObject"],
      "Resource": "arn:aws:s3:::amerseguros/*"
    },
    {
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::amerseguros"
    }
  ]
}
```

### 4.3 Usuario IAM y claves

1. IAM → Usuarios → crear `amer-api-s3` y adjuntarle la política anterior.
2. Pestaña **Credenciales de seguridad → Crear clave de acceso**.
3. Caso de uso: **Aplicación ejecutada fuera de AWS** (si el servidor no está en AWS).
4. Descripción sugerida: `API amer-seguros - adjuntos expediente`.
5. Copiar el *Access key ID* y el *Secret access key* al `.env`. El secret se muestra una sola
   vez; si se pierde hay que crear otra clave.

No usar credenciales del usuario root.

### 4.4 CORS del bucket (opcional)

La API entrega los archivos de forma autenticada, sin URL pública, por lo que el CORS solo es
necesario si el navegador consulta el bucket directamente. En ese caso:
S3 → bucket → Permisos → CORS → Editar.

```json
[
  {
    "AllowedOrigins": ["http://2.25.81.133:8080"],
    "AllowedMethods": ["GET", "HEAD"],
    "AllowedHeaders": ["*"],
    "ExposeHeaders": ["Content-Disposition", "Content-Length", "Content-Type"],
    "MaxAgeSeconds": 3000
  }
]
```

El origen se escribe sin barra final. Para producción conviene HTTPS con dominio propio.

## 5. Verificación

1. Reiniciar la API con el `.env` completo (comando de la sección 2).
2. Subir un adjunto desde la aplicación.
3. Refrescar el bucket en la consola de S3: el archivo debe aparecer en **Objetos**.

Errores frecuentes en `docker compose logs api`:

| Error | Causa |
|---|---|
| `AccessDenied` | La política IAM no está adjunta al usuario o el ARN no coincide con el bucket |
| `InvalidAccessKeyId` / `SignatureDoesNotMatch` | Clave mal copiada o con espacios |
| `NoSuchBucket` | Nombre o región del bucket incorrectos |

## 6. Estabilidad: salud, reinicio automático y registros (HU-046)

### 6.1 Qué cambió

| Qué | Valor | Variable |
|---|---|---|
| Conexión a PostgreSQL | 5 s para conectar; keepalives 30/10/3 | `DJANGO_DB_CONNECT_TIMEOUT` |
| Sentencia SQL | 30 s como máximo | `DJANGO_DB_STATEMENT_TIMEOUT` (`0` = sin límite) |
| Espera por un candado | 10 s | `DJANGO_DB_LOCK_TIMEOUT` |
| Transacción abierta sin actividad | 60 s | `DJANGO_DB_IDLE_TX_TIMEOUT` |
| Correo (SMTP) | 10 s por operación; 25 envíos como máximo por «procesar» desde la app | `DJANGO_EMAIL_TIMEOUT`, `NOTIFICACIONES_LIMITE_POR_PETICION` |
| S3 | 5 s conectar, 20 s leer, 2 intentos | `AWS_S3_CONNECT_TIMEOUT`, `AWS_S3_READ_TIMEOUT`, `AWS_S3_MAX_INTENTOS` |
| Memoria del contenedor `api` | 1 GiB | `API_MEM_LIMIT` |
| waitress | `--threads=8 --channel-timeout=60` (cierra conexiones inactivas; no corta peticiones en curso) | — |
| nginx → API | `proxy_connect_timeout 5s`, `proxy_send_timeout 60s`, `proxy_read_timeout 120s` | `amerpolizaapp/app/nginx.conf` |
| Peticiones lentas en el registro | más de 5 s | `AMER_PETICION_LENTA_SEGUNDOS` |

Los cambios del contenedor (HEALTHCHECK, `--channel-timeout`, nginx) exigen **reconstruir** las
imágenes (`up -d --build`, sección 2). `migrate` ya corre sin el límite de 30 s al arrancar.

Comandos largos dentro del contenedor (importaciones, avisos con muchos envíos):

```bash
docker compose -f docker-compose.yml -f docker-compose.db.yml exec \
  -e DJANGO_DB_STATEMENT_TIMEOUT=0 api python manage.py importar_excel ...
```

### 6.2 Chequeo de salud

`GET /api/salud` (sin sesión) hace `SELECT 1` y responde `200 {"estado": "ok"}` o
`503 {"estado": "sin_base_de_datos"}`. El `Dockerfile` del API lo usa en su `HEALTHCHECK`
(`python -m config.chequeo_salud`, cada 30 s, 3 fallos seguidos ⇒ `unhealthy`) y `web` espera a
que `api` esté `healthy` para arrancar. Ver el estado:

```bash
docker compose -f docker-compose.yml -f docker-compose.db.yml ps        # (healthy) / (unhealthy)
docker inspect --format '{{json .State.Health}}' $(docker compose ps -q api)
curl -s http://localhost:8080/api/salud                                  # desde el servidor
```

### 6.3 Reinicio automático si queda `unhealthy`

Docker **no** reinicia un contenedor por estar `unhealthy`: `restart: unless-stopped` sólo actúa si
el proceso termina (p. ej. si lo mata el límite de memoria). Dos opciones:

**a) Contenedor autoheal** (recomendado). El servicio `api` ya tiene la etiqueta `autoheal=true`.
Crear `docker-compose.autoheal.yml`:

```yaml
services:
  autoheal:
    image: willfarrell/autoheal:1.2.0
    environment:
      AUTOHEAL_CONTAINER_LABEL: autoheal
      AUTOHEAL_INTERVAL: 30
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
    restart: unless-stopped
```

y levantarlo agregando `-f docker-compose.autoheal.yml` a los comandos de la sección 2. Ojo: monta
el socket de Docker (control total del host); es la práctica habitual, pero AMER debe aceptarlo.

**b) Cron en el host** (sin acceso al socket desde un contenedor), cada 2 minutos:

```cron
*/2 * * * * cd /ruta/al/repo && [ "$(docker inspect --format '{{.State.Health.Status}}' $(docker compose -f docker-compose.yml -f docker-compose.db.yml ps -q api))" = "unhealthy" ] && docker compose -f docker-compose.yml -f docker-compose.db.yml restart api >> /var/log/amer-autoheal.log 2>&1
```

### 6.4 Sacar los registros después de una caída

Antes de reiniciar (si se puede), guardar la evidencia:

```bash
# Registro del API de las últimas 48 h, con hora (los 500 traen su traza completa)
docker compose -f docker-compose.yml -f docker-compose.db.yml logs --since 48h --timestamps api > api-$(date +%F).log

# ¿Lo mató el límite de memoria? ¿Cuántas veces se reinició? ¿Cómo terminó?
docker inspect --format 'OOMKilled={{.State.OOMKilled}} ExitCode={{.State.ExitCode}} Restarts={{.RestartCount}} FinishedAt={{.State.FinishedAt}}' $(docker compose ps -q api)

# Historial del chequeo de salud
docker inspect --format '{{json .State.Health}}' $(docker compose ps -q api)

# Memoria y CPU en vivo
docker stats --no-stream

# El kernel también deja rastro de los OOM
sudo dmesg -T | grep -i -E "killed process|out of memory"
```

Qué buscar en el registro: `Error no controlado en /api/...` y `Internal Server Error` (500 con
traza), `Petición lenta: GET /api/... → 200 en 12.3 s` (ruta y duración, sin datos de clientes),
`canceling statement due to statement timeout` (una consulta superó 30 s), `could not obtain lock`
(candado de más de 10 s) y `Chequeo de salud: la base de datos no responde`.

Los registros de Docker rotan (10 archivos de 20 MB por contenedor, `docker-compose.yml`).
