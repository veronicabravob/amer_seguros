# HU-026 — Notificaciones automáticas al cliente

## Why

La renovación depende hoy de que el asesor se acuerde de llamar. Las preferencias de notificación
y la autorización de tratamiento de datos ya se capturan en la ficha del cliente (HU-009, HU-010),
pero nadie las usa. Este cambio envía el aviso de vencimiento con dos condiciones innegociables:
respetar la autorización de datos (Ley 1581 de 2012) y no duplicar envíos.

## What Changes

- Nueva app `apps/notificaciones` con el modelo `Notificacion` (registro de cada aviso: fecha,
  canal, destinatario, resultado, intentos) y la clave única del hecho notificable.
- Proceso diario idempotente `services.procesar`, expuesto como comando programable
  `manage.py enviar_avisos [--fecha] [--cliente] [--simular]` y como
  `POST /api/notificaciones/procesar` (sólo Administrador).
- Ventanas de aviso de vencimiento configurables (por defecto 30 y 7 días antes del fin); un aviso
  por póliza, vigencia y ventana.
- Reintentos ante fallo del servicio de correo (hasta 3) y reporte al asesor (correo y actividad)
  cuando el aviso no se puede entregar.
- Cada envío queda en la actividad de la póliza y del cliente (nueva acción de bitácora
  `notificar`) y en `GET /api/notificaciones?cliente=&poliza=`.
- Acción masiva "Enviar aviso de vencimiento" en la barra de pólizas (motor de HU-024), con las
  mismas reglas de autorización y preferencias.
- Matriz de permisos: `notificaciones.enviar` (Administrador, Asesor) y `notificaciones.procesar`
  (Administrador).
- Correo por el backend de Django: consola en desarrollo, memoria en pruebas, SMTP configurable en
  producción con variables de entorno documentadas.

## Capabilities

### New Capabilities
- `notificaciones-cliente`: avisos automáticos y manuales al cliente con registro de envíos.

### Modified Capabilities
- `control-acceso`: dos acciones nuevas en la matriz (`notificaciones.enviar`,
  `notificaciones.procesar`).

## Impact

**Código nuevo / modificado**
- `api/apps/notificaciones/` (modelo y migración, `services`, `plantillas`, `api`, comando
  `enviar_avisos`, `tests/`), `api/apps/core/models.py` (acción `notificar` y su migración),
  `api/apps/usuarios/permisos.py`, `api/config/api.py`, `api/config/settings/*.py`,
  `api/.env.example`, `api/tests/test_permisos_endpoints.py`.
- `app/src/api/sesion.ts`, `PolizasListPage.tsx` (acción "Enviar aviso") y sus pruebas.
- `e2e/specs/hu-026-notificaciones.spec.ts`, `e2e/apoyo/notificaciones.ts`.

**No se toca**
- Cobros (HU-029): el aviso de cobro queda como punto de extensión (`hechos_de_cobro`).
- Renovación (HU-016, E6), WhatsApp/SMS, plantillas editables y tarjeta de cumpleaños.
