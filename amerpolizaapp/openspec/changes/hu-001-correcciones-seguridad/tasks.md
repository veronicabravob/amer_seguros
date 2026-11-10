## 1. Bloqueo por intentos (RN-2)

- [x] 1.1 Responder `429` en el 5.º fallo (no en el 6.º): tras registrar un fallo se vuelve a evaluar el bloqueo; verificar con pruebas de servicio y de endpoint (cuatro `401`, el quinto `429`)
- [x] 1.2 Crear `ControlIngreso` (una fila por correo, `bloqueado_desde`) y contar los 15 minutos desde el 5.º fallo; verificar con fallos a los 0, 3, 6, 9 y 14 minutos: bloqueado a los 20 min y libre a los 29
- [x] 1.3 Tras vencer un bloqueo, los fallos que lo causaron no vuelven a contar; verificar con una prueba
- [x] 1.4 Decidir comprobación, registro y bloqueo bajo `transaction.atomic` + `select_for_update` sobre la fila del correo; en SQLite, `transaction_mode = IMMEDIATE`; verificar con una prueba de carrera (contraseña correcta verificada justo antes de que otro intento bloquee → `429`)

## 2. Renovación de la sesión (RN-3)

- [x] 2.1 Reemitir JWT y cookie cada vez que se escribe `ultimo_uso`; verificar que una sesión usada a las 2 h de la emisión sigue viva a las 9 h y que la cookie reemitida dura 8 h desde la petición
- [x] 2.2 `jwt.decode` con `require: [exp, jti, sub]`; verificar con tokens a los que les falta cada *claim*

## 3. CSRF

- [x] 3.1 `ProteccionCsrfMiddleware`: `X-AMER-Solicitud: 1` y `Content-Type: application/json` (si hay cuerpo) en métodos no seguros con cookie y siempre en `POST /api/auth/login`; `403 {codigo: "csrf"}` si faltan; verificar con pruebas de login, logout con cookie, `PUT`/`PATCH`/`DELETE`, métodos seguros y Bearer sin cookie

## 4. Token fuera del cuerpo

- [x] 4.1 `POST /api/auth/login` responde `{usuario}` sin `token`; verificar que el valor de la cookie no aparece en el cuerpo
- [x] 4.2 `Authorization: Bearer` sólo con `DEBUG` o `SESION_ACEPTAR_BEARER`; verificar que fuera de ellos responde `401`

## 5. Menores

- [x] 5.1 `LoginIn` con `correo` ≤ 254 y `password` ≤ 128; verificar `422` al excederlos
- [x] 5.2 `logout` idempotente: `200` y cookie borrada sin token, con token inválido o caducado; revoca la sesión si la firma es válida; verificar con pruebas
- [x] 5.3 `purgar_sesiones` borra también `IntentoIngreso` y `ControlIngreso` más viejos que la retención; verificar con pruebas
- [x] 5.4 `prod.py`: `SECURE_PROXY_SSL_HEADER`, `LOGGING` a consola, `X_FRAME_OPTIONS` + middleware, BD por variables `DJANGO_DB_*`, `SESION_ACEPTAR_BEARER = False`, `API_DOCS_HABILITADOS = False`; verificar cargando el módulo con variables de entorno de prueba

## 6. Fuera del alcance de `apps/usuarios` (pendiente)

- [ ] 6.1 `config/api.py`: construir `NinjaAPI` con `docs_url`/`openapi_url` en `None` cuando `settings.API_DOCS_HABILITADOS` sea `False`
- [ ] 6.2 `apps/core/tests/test_errores.py::test_entrada_invalida_desde_el_api_real`: enviar `X-AMER-Solicitud: 1`
- [ ] 6.3 Frontend: enviar `X-AMER-Solicitud: 1` y dejar de leer `token` en la respuesta del login
- [ ] 6.4 E2E de HU-001: el bloqueo se ve en el 5.º intento, no en el 6.º
