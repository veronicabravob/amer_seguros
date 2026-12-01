# Diseño — HU-046 Estabilidad del backend

## D1. Tiempos límite de PostgreSQL

`configuracion_bd` agrega a PostgreSQL `OPTIONS` con `connect_timeout`, `keepalives*` y
`options = "-c statement_timeout=30s -c lock_timeout=10s -c idle_in_transaction_session_timeout=60s"`.
Las opciones de la consulta de `DATABASE_URL` ganan; en `options` se agregan sólo los parámetros
que la URL no fija, antes de los suyos. Variable vacía = valor por omisión; `0` desactiva. SQLite
no cambia. `CONN_HEALTH_CHECKS = True` evita usar una conexión persistente muerta.

Comandos largos: `DJANGO_DB_STATEMENT_TIMEOUT=0` en el entorno del comando; el `CMD` de la imagen
lo hace para `migrate`. No se quita el límite automáticamente en los comandos de gestión: el cron
de `enviar_avisos` y las importaciones hacen sentencias cortas, y un límite que desaparece sin que
nadie lo pida es justo lo que se quería evitar.

## D2. Correo fuera de la transacción y acotado

- `_ConexionCompartida` (en un `ContextVar`) abre la conexión del backend una sola vez
  (`connection.open()`; sin eso el backend SMTP abre y cierra en cada envío). Tras un fallo la
  cierra (el siguiente envío reconecta) y tras `FALLOS_PARA_CORTAR = 3` seguidos da el servicio por
  caído: los envíos siguientes fallan al instante y `procesar` deja de intentar.
- `procesar(limite=None)`: el comando no tiene tope; el endpoint pasa
  `NOTIFICACIONES_LIMITE_POR_PETICION` (25). Lo que no se alcanza a intentar cuenta en `pendientes`
  y **no se registra**: la siguiente corrida lo vuelve a encontrar (los hechos son idempotentes por
  su `clave`).
- Acción masiva: `AccionMasiva.ejecutar` puede devolver una función; el motor la llama después de
  confirmar el `atomic()` del registro (equivale a `on_commit`, pero sabiendo si falló para
  informarlo en el resultado del lote). `AccionMasiva.contexto` envuelve todo el lote (una
  conexión). `enviar_aviso` registra en la transacción y envía después.
- Un aviso manual que falla ya no se revierte (antes el `atomic` del registro lo deshacía): queda
  `agotada`, sin reintentos automáticos ni reporte al asesor, con el evento «no entregado». Es más
  fiel a RN-3 de HU-026 (cada intento deja una fila) y el resultado del lote no cambia.

## D3. Límites de la vigencia

Puros en `polizas/vigencia.py`: años entre 2000 y 2100 (inicio, fin y expedición) y fin ≤ inicio +
10 años. `Poliza.clean()` los aplica (sólo se toca `clean()`, con import local, para no chocar con
el cambio paralelo de `models.py`); `PolizaIn` valida el año con `AfterValidator` (422). La
importación rechaza la fila con un `ERROR` en la columna de la fecha y sigue. `numero_de_cuotas` se
acota a `MAX_CUOTAS = 120` (10 años mensuales) y la importación de cartera rechaza un `n/N` con
N > 120.

10 años y no 5: las pólizas de cumplimiento con amparo de estabilidad de obra cubren el contrato
más 5 años. Queda como duda para AMER (ver la HU).

## D4. Argon2

`Argon2Owasp(Argon2PasswordHasher)` con `memory_cost=19456`, `time_cost=2`, `parallelism=1`. Mismo
algoritmo (`argon2`): verifica hashes viejos (los parámetros van en el hash) y `must_update` los
reescribe al entrar. El `Argon2PasswordHasher` de Django **no** se deja en la lista: Django arma un
diccionario algoritmo → hasher en el que el último gana, así que sobraría y confundiría. PBKDF2 se
conserva.

## D5. Salud y contenedores

`GET /api/salud` es una vista Django simple (no Ninja: no es parte del contrato ni exige permiso;
la prueba de HU-020 que exige permiso en cada operación de Ninja sigue valiendo), montada antes de
`api/` y exenta de `SECURE_SSL_REDIRECT`. `config/chequeo_salud.py` (sólo biblioteca estándar) la
llama con el primer host de `DJANGO_ALLOWED_HOSTS` y `X-Forwarded-Proto: https`. Docker no reinicia
contenedores `unhealthy`: `DEPLOY.md` documenta autoheal o un cron.

## D6. Concurrencia

- `cuotas.asegurar` bloquea la póliza (`select_for_update`) dentro de un `atomic` antes de mirar si
  faltan cuotas.
- `core.consecutivos.siguiente(clave, modelo)`: bloquea la fila `Contador(clave)` (la crea si no
  existe, tolerando la carrera) y devuelve `max(contador, Max(tabla)) + 1`, así no choca con datos
  previos al contador. Se usa en `GA-` y `PC-`. Los recibos de caja ya bloqueaban su sede (su
  consecutivo es por sede) y no se tocan.
- `posibles_duplicados` prefiltra en SQL con un `OR` de: documento normalizado, correo, teléfono
  sin separadores (`Replace` anidados) que termina en los dígitos buscados, y `nombre_normalizado`
  que contiene la palabra más larga de la llave del nombre. Es un superconjunto de lo que la regla
  en Python acepta (salvo un nombre escrito todo con letras sueltas, caso que se acepta perder).

## D7. Registro

`PeticionesLentasMiddleware` (el primero) mide la petición y registra en `amer.peticiones` el
método, la ruta declarada (`resolver_match.route`, sin valores) o la ruta sin consulta, el estado
y la duración. `prod.py` declara `django.request` a consola en `WARNING` (los 500 de fuera de Ninja
con traza; los de Ninja ya salían con traza por `config.api.error_interno`).
