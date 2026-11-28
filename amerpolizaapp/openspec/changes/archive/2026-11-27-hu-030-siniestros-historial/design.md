## Context

- El catálogo de estados de siniestro (HU-006) tiene nombre, color y activo; la semilla trae
  Solicitado, En proceso, Objetado y Pagado.
- Toda acción relevante sobre la póliza escribe un evento en `apps.core.Bitacora` con
  `entidad = "polizas.Poliza"`: alta (HU-012/014), renovación (HU-016), anexos (HU-027), archivos
  (HU-028), gestiones y pagos (HU-029). Los eventos del expediente llevan `datos.tipo`.
- La cadena de renovaciones vive en `Poliza.poliza_origen` / `renovaciones` (HU-016).

## Goals / Non-Goals

**Goals:** registrar siniestros con estado inicial, cambiar su estado con traza, advertir la
ocurrencia fuera de la vigencia, y un historial consolidado e inalterable.

**Non-Goals:** flujo de reclamación con la aseguradora, adjuntos del siniestro, valor indemnizado,
siniestralidad en el tablero, edición o borrado del historial.

## Decisions

### D1 — Modelos

`Siniestro(ModeloAuditable)`: póliza, consecutivo por póliza, fecha de ocurrencia, descripción,
valor reclamado (> 0), estado (FK al catálogo, PROTECT) y `fuera_de_vigencia` (confirmado).
`CambioEstadoSiniestro(RegistroInmutable)`: siniestro, estado anterior (nulo en el alta), estado
nuevo, autor y fecha (RN-1).

### D2 — Estado inicial (CA-1)

El alta queda en el estado del catálogo llamado "Solicitado" (sin mayúsculas ni acentos). Si no
existe o está inactivo → `409 sin_estado_inicial`. El alta escribe el primer cambio (— →
Solicitado).

### D3 — Transiciones (decisión abierta 1)

Libres: cualquier estado **activo** del catálogo distinto del actual. Mismo estado → `409
mismo_estado`; estado inactivo o inexistente → `422`. Si el producto define un flujo, el catálogo
necesitará orden.

### D4 — Permisos (decisión abierta 4)

Consultar: `polizas.ver`. Registrar y cambiar estado: `polizas.editar` sobre la póliza (el
Administrador todas, el asesor sólo las suyas). Cobros y Recepción → 403. Sin cambios en la matriz.

### D5 — Ocurrencia fuera de la vigencia (CA-3)

Fecha futura → `422`. Fuera de `[inicio, fin]` sin `confirmar_fuera_de_vigencia: true` → `409
fuera_de_vigencia` con la vigencia en el mensaje; la interfaz muestra la advertencia y pide
confirmar. Confirmado, el siniestro queda marcado "Fuera de la vigencia".

### D6 — Fuente del historial (decisión abierta 2)

Bitácora de eventos escrita al ocurrir cada acción (no una reconstrucción consultando tablas):
es la única fuente, append-only (RN-2), la misma de la actividad de la póliza y del cliente.

### D7 — Contenido del historial (CA-4)

`GET /api/polizas/{id}/historial` devuelve, en orden cronológico inverso y sin límite:
- todos los eventos de la póliza, con un tipo: creación, renovación (la que cerró esta póliza),
  cambio de estado, anexo, archivo (carga y eliminación), gestión de cobro, pago, siniestro (alta y
  cambios de estado), edición;
- de la cadena de renovaciones, el alta de la póliza de origen y de sus renovaciones (tipo
  renovación, con su número y enlace);
- por entrada: tipo, resumen, autor, fecha y los cambios antes/después si los hay.

### D8 — Inalterable (CA-5)

No existen rutas de edición ni de borrado del historial (`PUT/PATCH/DELETE` → 405) ni acciones en la
interfaz. `Bitacora.save()` rechaza actualizar un evento existente y `delete()` se niega.

### D9 — API

| Método | Ruta | Permiso | Respuestas |
|---|---|---|---|
| GET | `/api/polizas/{id}/siniestros` | `polizas.ver` | 200 con estados y traza |
| POST | `/api/polizas/{id}/siniestros` | `polizas.editar` | 201, 403, 404, 409, 422 |
| PATCH | `/api/siniestros/{id}/estado` | `polizas.editar` | 200, 403, 404, 409, 422 |
| GET | `/api/polizas/{id}/historial` | `polizas.ver` | 200 |

El contador de la pestaña Siniestros cuenta los siniestros de la póliza; un estado usado por un
siniestro ya no se puede eliminar del catálogo (sólo inactivar).
