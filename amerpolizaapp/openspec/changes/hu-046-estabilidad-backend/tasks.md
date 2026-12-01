## 1. Base de datos

- [x] 1.1 `configuracion_bd`: tiempos límite y keepalives por omisión para PostgreSQL, por variables, combinables con `DATABASE_URL`, y `CONN_HEALTH_CHECKS`; pruebas de `configuracion_bd`
- [x] 1.2 `migrate` del contenedor con `DJANGO_DB_STATEMENT_TIMEOUT=0`; documentar comandos largos

## 2. Correo

- [x] 2.1 Conexión compartida con corte tras 3 fallos seguidos; `procesar(limite=…)` con `pendientes`
- [x] 2.2 `POST /api/notificaciones/procesar` con tope `NOTIFICACIONES_LIMITE_POR_PETICION`
- [x] 2.3 Motor de lotes: trabajo después de confirmar y contexto del lote; `enviar_aviso` envía fuera de la transacción
- [x] 2.4 `EMAIL_TIMEOUT` 10 s por omisión; pruebas

## 3. Vigencia y cuotas

- [x] 3.1 Límites puros en `vigencia.py`; `Poliza.clean()` y `PolizaIn` los aplican
- [x] 3.2 `numero_de_cuotas` con tope 120; importación de pólizas y de cartera rechazan filas absurdas

## 4. S3, Argon2, salud y contenedores

- [x] 4.1 `AWS_S3_CLIENT_CONFIG` con tiempos límite
- [x] 4.2 `Argon2Owasp` primero; prueba de hash viejo que entra y se actualiza
- [x] 4.3 `GET /api/salud`, `config/chequeo_salud.py`, `HEALTHCHECK`, compose (healthcheck, memoria, `depends_on` sano, rotación de registros), nginx y waitress
- [x] 4.4 `DEPLOY.md` (autoheal o cron, cómo sacar registros) y `docs/despliegue.md`

## 5. Concurrencia y registro

- [x] 5.1 `cuotas.asegurar` con `select_for_update`
- [x] 5.2 `Contador` y `consecutivos.siguiente` en giros y pagos de comisión
- [x] 5.3 `posibles_duplicados` prefiltrado en SQL
- [x] 5.4 `PeticionesLentasMiddleware` y `django.request` a consola
