# estabilidad-backend Specification

## Purpose
Mantener el API disponible aunque la base de datos, el correo o S3 se demoren: tiempos límite,
trabajo acotado por petición, límites de datos que disparan trabajo masivo, chequeo de salud,
registro útil tras una caída y concurrencia segura en consecutivos (HU-046).

## Requirements

### Requirement: Tiempos límite de la base de datos

Con PostgreSQL, el sistema DEBE (MUST) abrir cada conexión con un tiempo límite de conexión
(5 s), keepalives TCP (30/10/3) y los parámetros de sesión `statement_timeout` (30 s),
`lock_timeout` (10 s) e `idle_in_transaction_session_timeout` (60 s), y DEBE descartar una conexión
persistente caída al empezar la petición (`CONN_HEALTH_CHECKS`). Cada valor DEBE poder cambiarse
por una variable de entorno (`0` desactiva los de sesión; vacía toma el valor por omisión) y lo que
traiga `DATABASE_URL` DEBE prevalecer.

#### Scenario: Valores por omisión

- **GIVEN** las variables `DJANGO_DB_*` de PostgreSQL sin tiempos límite
- **WHEN** se arma la configuración de la base de datos
- **THEN** `OPTIONS` lleva `connect_timeout` 5, keepalives 30/10/3 y `options` con los tres parámetros de sesión
- **AND** `CONN_HEALTH_CHECKS` es verdadero

#### Scenario: Un comando largo sin límite por sentencia

- **WHEN** se define `DJANGO_DB_STATEMENT_TIMEOUT=0`
- **THEN** la sesión lleva `statement_timeout=0` y conserva los demás límites

#### Scenario: La URL manda

- **WHEN** `DATABASE_URL` trae `connect_timeout=15` y `options=-c statement_timeout=0`
- **THEN** se usan esos valores y se agregan sólo los límites que la URL no fija

### Requirement: Correo fuera de las transacciones y acotado por petición

El sistema NO DEBE (MUST NOT) enviar correo dentro de una transacción de base de datos. Un proceso
o un lote DEBE reutilizar una sola conexión de correo y, tras 3 fallos seguidos, DEBE dejar de
intentar y dejar el resto pendiente. `POST /api/notificaciones/procesar` DEBE intentar como mucho
`NOTIFICACIONES_LIMITE_POR_PETICION` envíos (25) y responder en `pendientes` cuántos quedaron para
el comando `enviar_avisos`. El tiempo límite de cada operación SMTP DEBE ser 10 s por omisión.

#### Scenario: Tope por petición

- **GIVEN** tres pólizas en ventana de aviso y un tope de 2
- **WHEN** se procesa
- **THEN** se envían 2 avisos y `pendientes` es 1
- **AND** la corrida siguiente envía el que faltaba sin repetir los otros

#### Scenario: Servicio de correo caído

- **GIVEN** cinco avisos por enviar y el servicio de correo rechazando todo
- **WHEN** se procesa
- **THEN** se intentan 3 envíos, los otros 2 quedan en `pendientes` sin registrarse

#### Scenario: Aviso masivo después de confirmar

- **WHEN** un asesor envía el aviso de vencimiento a varias pólizas desde la acción masiva
- **THEN** cada aviso se registra en su transacción y el correo sale después de confirmarla, por una sola conexión
- **AND** si el envío falla, el resultado del lote muestra el motivo y el aviso queda registrado como no entregado, sin reintentos automáticos

### Requirement: Límites de la vigencia y del plan de cuotas

El sistema DEBE (MUST) rechazar una póliza cuyas fechas de inicio, fin o expedición tengan un año
fuera de 2000–2100, o cuya vigencia supere 10 años, tanto en el alta y la edición (422) como en la
importación (la fila queda rechazada con el motivo y la importación continúa). El plan de cuotas NO
DEBE superar 120 cuotas.

#### Scenario: Año mal digitado en el alta

- **WHEN** se envía `POST /api/polizas` con `fecha_fin` `9999-12-31`
- **THEN** el sistema responde `422`

#### Scenario: Vigencia de décadas en la importación

- **WHEN** una fila del archivo de pólizas trae una vigencia de más de 10 años o un año fuera de rango
- **THEN** la fila no se importa, el reporte lo anota como error en la columna de la fecha y las demás filas siguen

#### Scenario: Tope del plan

- **WHEN** se calcula el plan mensual de una vigencia absurda que ya estaba guardada
- **THEN** el plan tiene como máximo 120 cuotas

### Requirement: Chequeo de salud

El sistema DEBE (MUST) responder `GET /api/salud` sin sesión con `200 {"estado": "ok"}` cuando la
base de datos contesta y `503 {"estado": "sin_base_de_datos"}` cuando no, sin datos sensibles y sin
redirigir a HTTPS. La imagen del API DEBE usarlo como `HEALTHCHECK`.

#### Scenario: Base disponible

- **WHEN** se llama `GET /api/salud` sin cookie
- **THEN** responde `200 {"estado": "ok"}`

#### Scenario: Base caída

- **GIVEN** la base de datos no responde
- **WHEN** se llama `GET /api/salud`
- **THEN** responde `503 {"estado": "sin_base_de_datos"}`

### Requirement: Contraseñas con Argon2 de memoria acotada

El sistema DEBE (MUST) guardar las contraseñas con Argon2id de 19 MiB, 2 iteraciones y 1 carril, y
DEBE aceptar las contraseñas guardadas con los parámetros anteriores, actualizándolas al ingresar.

#### Scenario: Hash anterior

- **GIVEN** un usuario con la contraseña guardada con Argon2 de 100 MiB
- **WHEN** ingresa con su contraseña
- **THEN** el ingreso responde `200`
- **AND** la contraseña queda guardada con 19 MiB

### Requirement: Registro de errores y peticiones lentas

El sistema DEBE (MUST) dejar en la consola cada error 500 con su traza y cada petición de más de
`PETICION_LENTA_SEGUNDOS` (5 s) con el método, la ruta declarada (sin identificadores ni consulta),
el estado y la duración, sin datos personales.

#### Scenario: Petición lenta

- **WHEN** una petición a `/api/clientes/987654?q=…` tarda más de 5 s
- **THEN** el registro dice `Petición lenta: GET /api/clientes/<cliente_id> → …` sin el identificador ni la consulta

### Requirement: Consecutivos y cuotas sin choques por concurrencia

Los consecutivos globales de giros (`GA-`) y pagos de comisión (`PC-`) DEBEN (MUST) asignarse bajo
el bloqueo de una fila contador de la serie, de modo que dos registros simultáneos no tomen el mismo
número. La materialización de cuotas de una póliza DEBE bloquear la póliza antes de comprobar si
faltan. La consulta de posibles duplicados DEBE filtrar en la base de datos en lugar de cargar
todos los clientes.

#### Scenario: Consecutivo con datos previos

- **GIVEN** registros existentes en la tabla y un contador nuevo
- **WHEN** se piden dos consecutivos en una transacción
- **THEN** son el máximo existente + 1 y + 2

#### Scenario: Duplicado por teléfono con separadores

- **WHEN** se busca `+57 311 000 0001` y un cliente tiene `(311) 000-0001`
- **THEN** aparece como posible duplicado por teléfono
