# Autenticación

## Purpose

Establece la identidad de quien usa AMER Pólizas: permite ingresar con correo y contraseña, mantiene
una sesión con caducidad, protege todas las pantallas y todos los endpoints frente a peticiones sin
sesión, y permite cerrar la sesión dejando el token inservible.

## Requirements

### Requirement: Ingreso con credenciales válidas

El sistema DEBE (MUST) permitir a un usuario en estado `Activo` iniciar sesión enviando su correo y su
contraseña a `POST /api/auth/login`. En caso de éxito DEBE emitir un token de sesión en una cookie
`HttpOnly` y devolver en el cuerpo los datos del usuario autenticado (nombre, correo, rol, sede y
estado), y la interfaz DEBE llevarlo a `/dashboard` mostrando en la barra lateral el nombre y el
rol reales del usuario, no un valor fijo.

El token NO DEBE aparecer en el cuerpo de la respuesta: sólo viaja en la cookie, para que ningún
script de la página pueda leerlo. El encabezado `Authorization: Bearer` NO DEBE aceptarse como
credencial fuera de desarrollo y de pruebas.

El correo NO DEBE distinguir mayúsculas de minúsculas ni verse afectado por espacios al inicio o al
final. El correo NO DEBE superar 254 caracteres ni la contraseña 128; si los superan, el sistema
DEBE responder `422`.

#### Scenario: Credenciales correctas de usuario activo

- **WHEN** un usuario en estado `Activo` envía su correo y su contraseña correctos a `POST /api/auth/login`
- **THEN** el sistema responde `200` con `{"usuario": {nombre, correo, rol, sede, estado}}` y fija la cookie de sesión `HttpOnly`
- **AND** el cuerpo de la respuesta no incluye el token
- **AND** la interfaz redirige a `/dashboard`
- **AND** la barra lateral muestra el nombre y el rol de ese usuario

#### Scenario: El correo se normaliza antes de buscar la cuenta

- **WHEN** un usuario en estado `Activo` envía su correo con mayúsculas o con espacios sobrantes y la contraseña correcta
- **THEN** el sistema reconoce la cuenta e inicia la sesión igual que con el correo escrito en minúsculas

#### Scenario: Los datos de la sesión se consultan con el token

- **WHEN** se pide `GET /api/auth/me` con la cookie de una sesión válida
- **THEN** el sistema responde `200` con `{nombre, correo, rol, sede, estado}` del usuario dueño del token
- **AND** la respuesta NO incluye la contraseña ni su hash

#### Scenario: El encabezado Bearer no sirve en producción

- **GIVEN** la configuración de producción
- **WHEN** se llama a `GET /api/auth/me` con un token válido en `Authorization: Bearer` y sin cookie
- **THEN** el sistema responde `401`

#### Scenario: Entrada del login demasiado larga

- **WHEN** se envía a `POST /api/auth/login` un correo de más de 254 caracteres o una contraseña de más de 128
- **THEN** el sistema responde `422` sin verificar la contraseña

### Requirement: Rechazo de credenciales inválidas

El sistema DEBE (MUST) rechazar el ingreso cuando el correo no exista o la contraseña no coincida, DEBE
responder siempre con el mismo mensaje "Correo o contraseña incorrectos" sin revelar cuál de los dos
falló, y NO DEBE crear sesión ni emitir token.

El tiempo de respuesta NO DEBE permitir distinguir un correo inexistente de una contraseña
incorrecta.

#### Scenario: Correo inexistente

- **WHEN** alguien envía un correo que no corresponde a ninguna cuenta junto con cualquier contraseña
- **THEN** el sistema responde `401` con el mensaje "Correo o contraseña incorrectos"
- **AND** no emite token de sesión

#### Scenario: Contraseña incorrecta

- **WHEN** un usuario existente envía su correo con una contraseña que no coincide
- **THEN** el sistema responde `401` con el mensaje "Correo o contraseña incorrectos"
- **AND** el mensaje es idéntico al del correo inexistente
- **AND** no emite token de sesión

#### Scenario: La pantalla de ingreso muestra el error sin perder el correo escrito

- **WHEN** el ingreso es rechazado por credenciales inválidas
- **THEN** la pantalla muestra "Correo o contraseña incorrectos" en el mensaje de error
- **AND** conserva el correo escrito y vacía el campo de contraseña
- **AND** permanece en `/login`

### Requirement: Bloqueo de cuenta inactiva

El sistema DEBE (MUST) negar el ingreso a una cuenta en estado `Inactivo` aunque las credenciales sean
correctas, respondiendo con el mensaje "Tu cuenta está inactiva, contacta al administrador", y NO
DEBE emitir token.

Una sesión abierta DEBE dejar de ser válida si la cuenta pasa a `Inactivo` mientras la sesión sigue
viva, ya sea porque el Administrador la desactiva desde la gestión de usuarios (HU-019) o por
cualquier otro cambio de estado.

#### Scenario: Credenciales correctas con cuenta inactiva

- **WHEN** un usuario en estado `Inactivo` envía su correo y su contraseña correctos
- **THEN** el sistema responde `403` con el mensaje "Tu cuenta está inactiva, contacta al administrador"
- **AND** no emite token de sesión

#### Scenario: La cuenta se desactiva con la sesión abierta

- **GIVEN** un usuario con una sesión válida en curso
- **WHEN** su cuenta pasa a estado `Inactivo` y hace una nueva petición al API
- **THEN** el sistema responde `401` y la interfaz lo lleva a `/login`

### Requirement: Bloqueo temporal por intentos fallidos

Cuando un correo acumula 5 intentos de ingreso fallidos dentro de una ventana de 15 minutos, el
intento que completa los 5 fallos DEBE (MUST) recibir ya la respuesta de bloqueo, y el sistema DEBE
bloquear nuevos intentos para ese correo durante 15 minutos contados desde ese 5.º fallo, incluso
si la contraseña enviada es la correcta. Los intentos rechazados por el bloqueo NO DEBEN alargarlo.

El contador DEBE reiniciarse cuando un ingreso tiene éxito, cuando la ventana vence y cuando un
bloqueo vence: los fallos que causaron un bloqueo ya vencido no vuelven a contar.

La comprobación del bloqueo, el registro del intento y la decisión de bloquear DEBEN ser atómicas
por correo: peticiones simultáneas con el mismo correo NO DEBEN permitir evaluar más de 5
contraseñas fallidas antes del bloqueo.

#### Scenario: Cinco intentos fallidos del mismo correo en 15 minutos

- **GIVEN** un correo que ya acumula 4 intentos fallidos en los últimos 15 minutos
- **WHEN** ese correo falla un quinto intento
- **THEN** el sistema responde `429` con el mensaje "Demasiados intentos. Intenta de nuevo en 15 minutos"
- **AND** los intentos siguientes con ese correo reciben la misma respuesta durante 15 minutos, aun con la contraseña correcta

#### Scenario: El bloqueo dura 15 minutos desde el quinto fallo

- **GIVEN** un correo que falla a los 0, 3, 6, 9 y 14 minutos, quedando bloqueado en el minuto 14
- **WHEN** a los 20 minutos se envían las credenciales correctas
- **THEN** el sistema responde `429`
- **AND** a los 29 minutos las mismas credenciales inician la sesión con normalidad

#### Scenario: El bloqueo vence

- **GIVEN** un correo bloqueado por intentos fallidos
- **WHEN** han pasado 15 minutos desde el bloqueo y se envían las credenciales correctas
- **THEN** el sistema inicia la sesión con normalidad

#### Scenario: Un ingreso exitoso reinicia el contador

- **GIVEN** un correo con 3 intentos fallidos en la ventana vigente
- **WHEN** ese correo ingresa con la contraseña correcta y después vuelve a fallar 4 veces
- **THEN** el sistema NO bloquea la cuenta, porque el contador se reinició con el ingreso exitoso

#### Scenario: El bloqueo es por correo, no por navegador

- **GIVEN** un correo bloqueado por intentos fallidos
- **WHEN** se intenta ingresar con ese mismo correo desde otro navegador
- **THEN** el sistema responde igualmente `429`

#### Scenario: Intentos simultáneos no esquivan el bloqueo

- **GIVEN** un correo con 4 intentos fallidos
- **WHEN** llegan a la vez un intento con contraseña incorrecta y otro con la correcta, y el incorrecto se decide primero
- **THEN** el intento incorrecto responde `429` y bloquea el correo
- **AND** el intento con la contraseña correcta también responde `429`

### Requirement: Protección de rutas y de endpoints

Ninguna pantalla de la aplicación distinta de `/login` DEBE (MUST) ser alcanzable sin una sesión válida:
el sistema DEBE redirigir a `/login` y, tras un ingreso exitoso, llevar al usuario a la ruta que
había pedido. Toda petición al API sin token válido —ausente, mal formado, caducado o invalidado—
DEBE responder `401`, salvo `POST /api/auth/login` y `POST /api/auth/logout`.

El token DEBE llevar los *claims* `exp`, `jti` y `sub`; si falta alguno, es inválido.

La sesión DEBE caducar a las 8 horas sin actividad, medidas desde la última petición registrada
de la sesión; cada petición autenticada renueva ese plazo. Cada vez que se registra actividad, el
sistema DEBE reemitir el token y la cookie con 8 horas de vigencia desde ese momento, de modo que
la vigencia del token nunca termine antes que el plazo de inactividad.

#### Scenario: Acceso a una ruta protegida sin sesión y retorno a la ruta pedida

- **WHEN** alguien abre `/polizas` sin sesión válida
- **THEN** el sistema lo redirige a `/login`
- **AND** después de ingresar con credenciales correctas, lo lleva a `/polizas` y no a `/dashboard`

#### Scenario: Petición al API sin token

- **WHEN** se llama a cualquier endpoint del API distinto de `POST /api/auth/login` y `POST /api/auth/logout` sin token de sesión
- **THEN** el sistema responde `401`

#### Scenario: Petición al API con token manipulado

- **WHEN** se llama a un endpoint protegido con un token alterado, mal formado o sin `exp`, `jti` o `sub`
- **THEN** el sistema responde `401` y no revela información del usuario

#### Scenario: La sesión caduca por inactividad

- **GIVEN** una sesión sin ninguna petición durante más de 8 horas
- **WHEN** el usuario vuelve a usar la aplicación
- **THEN** el sistema responde `401` a su petición y la interfaz lo lleva a `/login`

#### Scenario: La actividad renueva el plazo de inactividad

- **GIVEN** una sesión que ha hecho peticiones dentro de las últimas 8 horas
- **WHEN** el usuario hace una petición nueva
- **THEN** el sistema la atiende con normalidad y el plazo de 8 horas vuelve a contar desde esa petición

#### Scenario: La sesión no muere antes de las 8 horas de inactividad

- **GIVEN** una sesión iniciada a las 0 h que hace una petición a las 2 h y ninguna más
- **WHEN** el usuario vuelve a las 9 h (7 h de inactividad)
- **THEN** el sistema atiende la petición, porque la petición de las 2 h reemitió el token y la cookie con 8 h de vigencia

### Requirement: Cierre de sesión

El sistema DEBE (MUST) permitir cerrar la sesión desde la interfaz mediante `POST /api/auth/logout`. El
token usado DEBE quedar invalidado de inmediato, y volver atrás en el navegador NO DEBE mostrar
datos de la agencia.

Cerrar sesión DEBE ser idempotente: sin token, o con un token inválido, vencido o de una sesión
caducada, el sistema DEBE responder `200` y borrar la cookie igualmente. Si el token tiene una
firma válida, aunque esté vencido, su sesión DEBE quedar revocada.

#### Scenario: Token invalidado y vuelta atrás sin datos

- **GIVEN** un usuario con sesión iniciada en `/dashboard`
- **WHEN** cierra sesión
- **THEN** el sistema responde `200`, invalida el token y lleva al usuario a `/login`
- **AND** usar ese mismo token en el API responde `401`
- **AND** volver atrás en el navegador muestra `/login` y ningún dato de la agencia

#### Scenario: Cerrar sesión no afecta a otras sesiones del mismo usuario

- **GIVEN** un usuario con sesión iniciada en dos navegadores distintos
- **WHEN** cierra sesión en uno de ellos
- **THEN** la sesión del otro navegador sigue siendo válida

#### Scenario: Cerrar sesión con la sesión ya caducada

- **GIVEN** un navegador cuya cookie apunta a una sesión caducada por inactividad
- **WHEN** se llama a `POST /api/auth/logout`
- **THEN** el sistema responde `200`, borra la cookie y deja la sesión revocada

#### Scenario: Cerrar sesión sin sesión

- **WHEN** se llama a `POST /api/auth/logout` sin cookie ni token
- **THEN** el sistema responde `200` y borra la cookie

### Requirement: Protección contra peticiones de otros sitios (CSRF)

Como la sesión viaja en una cookie que el navegador envía sola, el API DEBE (MUST) rechazar las
peticiones que un sitio ajeno podría disparar con ella. Toda petición a `/api/` con método
distinto de `GET`, `HEAD` y `OPTIONS` que lleve la cookie de sesión, y siempre
`POST /api/auth/login` (para impedir el *login CSRF*), DEBE traer el encabezado
`X-AMER-Solicitud: 1` y, si tiene cuerpo, `Content-Type: application/json`. Si no los trae, el
sistema DEBE responder `403` con `{"codigo": "csrf", "mensaje": "Solicitud no permitida",
"campo": null}` sin ejecutar la operación.

#### Scenario: Login sin el encabezado

- **WHEN** se envía `POST /api/auth/login` con credenciales correctas pero sin `X-AMER-Solicitud: 1`
- **THEN** el sistema responde `403` con `{"codigo": "csrf", "mensaje": "Solicitud no permitida", "campo": null}`
- **AND** no fija la cookie de sesión

#### Scenario: Login con un cuerpo que no es JSON

- **WHEN** se envía `POST /api/auth/login` con `X-AMER-Solicitud: 1` y `Content-Type: text/plain`, `application/x-www-form-urlencoded` o `multipart/form-data`
- **THEN** el sistema responde `403` con `codigo` `csrf`

#### Scenario: Petición que modifica con cookie y sin el encabezado

- **GIVEN** un navegador con una sesión válida
- **WHEN** envía `POST`, `PUT`, `PATCH` o `DELETE` a `/api/` con la cookie y sin `X-AMER-Solicitud: 1`
- **THEN** el sistema responde `403` con `codigo` `csrf` y la operación no se ejecuta

#### Scenario: Petición legítima de la SPA

- **GIVEN** un navegador con una sesión válida
- **WHEN** la SPA envía `POST` a `/api/` con `X-AMER-Solicitud: 1` y `Content-Type: application/json` (o sin cuerpo)
- **THEN** el sistema atiende la petición con normalidad

#### Scenario: Las lecturas no exigen el encabezado

- **WHEN** se envía `GET`, `HEAD` u `OPTIONS` a `/api/` con la cookie de sesión y sin `X-AMER-Solicitud`
- **THEN** el sistema no responde `403` por CSRF
