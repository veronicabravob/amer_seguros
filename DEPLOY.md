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
