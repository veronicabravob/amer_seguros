# HU-001 — Correcciones de seguridad de la autenticación

## Why

La revisión de HU-001 (archivada el 2026-09-11) encontró defectos confirmados en el backend de
autenticación:

- **RN-2 llegaba un intento tarde**: el 5.º fallo respondía `401` y sólo el 6.º recibía `429`.
- **El bloqueo no duraba 15 minutos desde el bloqueo**, sino desde el primer fallo de la
  ventana: con fallos repartidos el correo quedaba libre a los pocos minutos.
- **Carrera en el bloqueo**: comprobar y registrar el intento no eran atómicos, así que varias
  peticiones simultáneas podían probar más de 5 contraseñas.
- **La sesión podía morir tras 1 h de inactividad**: el `exp` del JWT y el `max_age` de la cookie
  eran absolutos de 8 h y sólo se renovaban en la última hora, contradiciendo RN-3.
- **Sin defensa CSRF explícita** para las peticiones con cookie, ni contra el *login CSRF*.
- **El token salía en el cuerpo del login**, al alcance de cualquier script, lo que anulaba la
  ventaja de la cookie `HttpOnly` (design D2). `Authorization: Bearer` se aceptaba también en
  producción.
- Menores: entrada del login sin límites de longitud, `jwt.decode` sin *claims* obligatorios,
  `logout` con token caducado respondía `401` sin borrar la cookie, `IntentoIngreso` crecía sin
  límite y `prod.py` carecía de proxy TLS, registro, `X-Frame-Options` y base de datos por entorno.

## What Changes

- **RN-2**: el intento que completa 5 fallos ya responde `429`; el bloqueo dura 15 minutos desde
  ese 5.º fallo (nueva tabla `ControlIngreso`, una fila por correo); comprobación, registro y
  bloqueo se deciden bajo `transaction.atomic` + `select_for_update` (SQLite: transacción
  `IMMEDIATE`).
- **RN-3**: cada vez que se escribe `ultimo_uso` (como mucho una vez por minuto) se reemiten el
  JWT y la cookie con 8 h desde ese momento; la inactividad la decide `ultimo_uso`.
- **CSRF** (contrato con el frontend): toda petición a `/api/` con método distinto de
  `GET`/`HEAD`/`OPTIONS` que lleve la cookie de sesión, y siempre `POST /api/auth/login`, DEBE
  traer `X-AMER-Solicitud: 1` y, si tiene cuerpo, `Content-Type: application/json`. Si no:
  `403 {"codigo": "csrf", "mensaje": "Solicitud no permitida", "campo": null}`.
- **BREAKING** — `POST /api/auth/login` responde `200 {"usuario": {nombre, correo, rol, sede,
  estado, iniciales}}` **sin** `token`. El token sólo viaja en la cookie `HttpOnly`.
- **BREAKING** — `Authorization: Bearer` sólo se acepta con `DEBUG` o en la configuración de
  pruebas (`SESION_ACEPTAR_BEARER`).
- **BREAKING** — `POST /api/auth/logout` deja de exigir sesión: responde `200` y borra la cookie
  aunque el token falte, sea inválido o esté caducado; si la firma es válida, revoca la sesión.
- `LoginIn` con `correo` ≤ 254 y `password` ≤ 128 caracteres (`422` si se exceden); `jwt.decode`
  exige `exp`, `jti` y `sub`; `purgar_sesiones` borra también intentos y controles viejos;
  `prod.py` endurecido.

## Capabilities

### New Capabilities
<!-- Ninguna. -->

### Modified Capabilities
- `autenticacion`: bloqueo temporal por intentos fallidos, protección de rutas y endpoints
  (renovación de la sesión y CSRF), ingreso con credenciales válidas (token sólo en cookie) y
  cierre de sesión (idempotente).

## Impact

**Código modificado (backend)**
- `api/apps/usuarios/`: `models.py` (`ControlIngreso`, `IntentoIngreso.creado_en`),
  `migrations/0002_control_ingreso.py`, `services.py`, `auth.py`, `api.py`, `schemas.py`,
  `middleware.py` (`ProteccionCsrfMiddleware`), pruebas.
- `api/config/settings/{base,dev,test,prod}.py`.

**Frontend (lo implementa otro agente)**
- El cliente de API envía `X-AMER-Solicitud: 1` en toda petición que no sea `GET`/`HEAD`/
  `OPTIONS`, incluido el login, y `Content-Type: application/json` cuando hay cuerpo.
- El login ya no recibe `token`; sólo `usuario`.
- Un `403` con `codigo: "csrf"` no es "sin permiso": indica un error del cliente.

**Pendiente fuera de `apps/usuarios`**
- `config/api.py` debe leer `settings.API_DOCS_HABILITADOS` para no publicar `/api/docs` ni
  `/api/openapi.json` en producción.
- `apps/core/tests/test_errores.py::test_entrada_invalida_desde_el_api_real` debe enviar
  `X-AMER-Solicitud: 1` al llamar al login.

**Dependencias**: ninguna nueva. PostgreSQL en producción requiere instalar `psycopg[binary]`.
