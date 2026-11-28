## 1. Backend

- [x] 1.1 App `apps/notificaciones`: modelo `Notificacion` y migración; acción de bitácora `notificar` (`core.0005`)
- [x] 1.2 Servicio: ventanas, hechos y clave (D3, D4), envío con reintentos y reporte al asesor (D5), plantillas (D6); pytest
- [x] 1.3 Comando `enviar_avisos` (D1) y configuración de correo por entorno documentada (D7)
- [x] 1.4 `GET /api/notificaciones`, `POST /api/notificaciones/procesar`; matriz `notificaciones.*` (D9); acción masiva `enviar_aviso` (D8)

## 2. Frontend

- [x] 2.1 `Accion` con `notificaciones.*`; "Enviar aviso" en la barra de pólizas con Vitest

## 3. Cierre

- [x] 3.1 `e2e/specs/hu-026-notificaciones.spec.ts` con un `test()` por Scenario
- [x] 3.2 Gate: ruff, makemigrations, pytest con cobertura, lint, tsc, Vitest, build, `openspec validate --strict` y la suite e2e completa
- [x] 3.3 Archivar el cambio, crear la spec `notificaciones-cliente` y fusionar `control-acceso`
