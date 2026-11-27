## Context

- HU-008/009 dejaron el modelo `Cliente` completo (datos, autorización, cinco preferencias,
  borradores) y `ClienteOut` con todos sus campos.
- Cada alta, borrador y cambio de estado ya escribe en `apps.core.models.Bitacora` con
  `entidad="clientes.Cliente"` y `entidad_id=<id>`.
- Las pólizas llegan con E4/E5 (HU-012..014): el bloque de pólizas se especifica completo, pero
  el backend lo sirve vacío hasta entonces (decisión abierta 2 del brief).

## Goals / Non-Goals

**Goals**
- Ficha con datos, pólizas, preferencias y actividad en una sola pantalla.
- Preferencias de notificación persistidas desde la ficha.
- "Cliente no encontrado" sin error técnico.

**Non-Goals**
- Editar datos o cambiar el estado (HU-011). Envío de notificaciones (HU-026).
- Pestañas Contactos, Archivos y Siniestros del prototipo (HU-028, HU-030).

## Decisions

### D1 — Ficha (`GET /api/clientes/{id}`)

Responde `ClienteFichaOut` = `ClienteOut` + `polizas` (conteo, el mismo punto de extensión del
listado). Se consulta sobre `services._base()`: un borrador o un id inexistente responden `404
no_encontrado`. Cualquier usuario con sesión la consulta.

### D2 — Pólizas del cliente (RN-1, CA-2, CA-3)

`services.polizas_del_cliente(cliente) -> list[dict]` es el punto de extensión: hoy `[]`; con
E4/E5, las pólizas donde el cliente es tomador **o** asegurado, más recientes primero. El
contrato ya queda fijado en `PolizaClienteOut {id, numero, ramo, aseguradora, prima, estado}`
(`prima` en `Decimal`). `GET /api/clientes/{id}/polizas` lo devuelve tal cual.

La pantalla lista cada póliza con número, ramo, aseguradora, prima y estado y la abre en
`/polizas/{id}`; sin pólizas muestra "Este cliente aún no tiene pólizas" con "Crear póliza"
(`/polizas/nueva?cliente={id}`, visible para quien puede editar clientes). La prueba E2E de CA-2
intercepta la respuesta de `/polizas` con datos de ejemplo hasta que existan pólizas reales.
Valores de comisión: no se muestran en la ficha (brief: Recepción no los ve, HU-020).

### D3 — Preferencias (CA-4, decisión abierta 3)

`PATCH /api/clientes/{id}/notificaciones` recibe cualquier subconjunto de las cinco preferencias
y `autoriza_datos` (`{"notif_cumpleanos": true}`) y devuelve la ficha. Activar la autorización
fija fecha y usuario como en el alta (HU-009 D5). Los interruptores **no** se deshabilitan sin
autorización: se guardan y el envío los ignora (`puede_notificar`, HU-026 CA-2); la ficha lo
avisa. Roles: `ROLES_EDICION`. Cada cambio deja un evento `editar` con
`datos={"cambios": {campo: {"antes", "despues"}}}` (el mismo formato que usará HU-011).

### D4 — Actividad (RN-2, decisión abierta 1)

`GET /api/clientes/{id}/actividad` lee la bitácora del cliente: últimos 10 eventos, del más
reciente al más antiguo (`-fecha`, `-id`). Respuesta `EventoOut {id, accion, resumen, usuario,
fecha, cambios}` donde `cambios` es la lista `{campo, antes, despues}` sacada de
`datos["cambios"]` (vacía si el evento no la trae). Una sola fuente para cliente, póliza e
historial.

### D5 — Pantalla

`ClienteDetailPage.tsx` deja de usar `mockData`. Bloques (sin pestañas, para no cambiar de
pantalla durante una llamada): encabezado (`.det-hd`, avatar, estado, tipo, documento,
teléfono, correo, ciudad), "Datos del cliente" (`.info-grid`), tarjeta lateral (pólizas,
categoría, estado, autorización), "Pólizas del cliente", "Notificaciones al cliente"
(`.notif-row` + `Switch`) y "Actividad reciente" (`.timeline`). Un `404` muestra "Cliente no
encontrado" con enlace al listado; otro error ofrece reintentar.

`data-testid`: `cliente-ficha`, `ficha-nombre`, `ficha-tipo`, `ficha-estado`,
`ficha-documento`, `ficha-telefono`, `ficha-correo`, `ficha-ciudad`, `ficha-polizas`,
`poliza-fila`, `polizas-vacio`, `btn-crear-poliza`, `notif-<preferencia>`,
`notif-sin-autorizacion`, `actividad`, `actividad-item`, `cliente-no-encontrado`.

## Risks / Trade-offs

- **CA-2 sin datos reales** hasta E4/E5: el contrato y la pantalla quedan probados con datos de
  ejemplo (Vitest y E2E con la respuesta interceptada); el backend devuelve `[]`.
- **Bitácora genérica**: los eventos de otras entidades no aparecen aquí aunque mencionen al
  cliente (p. ej. una póliza emitida); E4/E5 deberán escribir también un evento del cliente o
  ampliar `actividad_del_cliente`.
