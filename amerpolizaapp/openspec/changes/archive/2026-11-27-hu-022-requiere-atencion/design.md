## Context

- HU-021 dejó `apps.tablero` con `cartera(usuario)`: parte de `polizas_visibles` y recorta al
  asesor comercial a sus pólizas (`dashboard.ver` con alcance `propias`).
- El listado (HU-012) ya tiene los chips `vencida` y `por_vencer` en la URL (`/polizas?estado=`).
- La renovación (HU-016) y la bitácora de cobro (HU-029) todavía no existen: las construyen E6 y
  E9.
- El bloque del prototipo (`DashboardPage.tsx`) usa `.att-item`, `.att-dot`, `.att-type` con
  `.red` / `.amb` / `.teal` y un `btn btn-sm` por fila.

## Goals / Non-Goals

**Goals**
- Lista de trabajo priorizada, calculada en el backend, con la misma cartera que los indicadores.
- Cada fila lleva a una pantalla que resuelve el pendiente.
- Contrato preparado para los tipos Renovación y Cobro, sin inventar sus datos.

**Non-Goals**
- Enviar recordatorios (HU-026) ni registrar gestiones de cobro (HU-029).
- El asistente de renovación (HU-016, E6).

## Decisions

### D1 — Tipos y origen (decisión abierta 1)

| Tipo | Regla | Color | Hoy |
|---|---|---|---|
| `vencida` | `estado = Vigente` y `fecha_fin < hoy` (= chip "Vencidas") | `red` | Sí |
| `por_vencer` | `estado = Vigente` y `hoy <= fecha_fin <= hoy + 30` (= chip "Por vencer") | `amb` | Sí |
| `renovacion` | Renovación iniciada y sin emitir | `teal` | Punto de extensión `renovaciones_en_curso` (HU-016) |
| `cobro` | Cuota pendiente de la bitácora | `amb` | Punto de extensión `cobros_pendientes` (HU-029) |

Las vencidas y por vencer usan exactamente las condiciones de los chips del listado, así que "Ver
todo" muestra el mismo conjunto (decisión abierta 3). Las vencidas no tienen ventana: una póliza
que venció hace meses y sigue `Vigente` es un pendiente (hay que renovarla o cerrarla). Una póliza
renovada (`Renovada`) o cancelada no es `Vigente` y sale sola (RN-3).

### D2 — Orden y límite (RN-1, RN-2)

Por tipo en el orden de la tabla y, dentro de cada tipo, por `fecha_fin` ascendente (vencidas: la
más antigua arriba; por vencer: la de menos días arriba) y luego `id`. Se devuelven como máximo
10 elementos, más el total y el conteo por tipo.

### D3 — Acción de cada fila (CA-3; decisión abierta 2)

- `renovar` ("Renovar"): la póliza es renovable y el usuario puede editarla
  (`polizas.services.puede_editar`, HU-020). Hasta que exista HU-016 abre el detalle de la póliza
  (`/polizas/{id}`), donde está el botón "Renovar"; E6 cambia `rutaRenovacion()` en
  `app/src/api/tablero.ts` por la ruta del asistente precargado.
- `gestionar` ("Gestionar"): vencida sin "Renovar": abre la póliza.
- `contactar` ("Contactar"): por vencer sin "Renovar": abre la ficha del cliente (teléfono y
  correo). No envía nada (HU-026).
- `recordar` ("Recordar") queda reservado para el tipo Cobro (HU-029).

### D4 — "Ver todo" (CA-6)

El backend devuelve `ver_todo`: el chip del primer tipo (en orden) cuyo acumulado supera el
límite, es decir, el tipo donde empiezan los elementos que no se ven; si todo cupo, el chip del
tipo más urgente presente; `null` sin pendientes (el enlace lleva a `/polizas`). Sólo
`vencida` y `por_vencer` tienen chip en el listado.

### D5 — Contrato `GET /api/dashboard/atencion`

```json
{
  "total": 5,
  "por_tipo": {"vencida": 2, "por_vencer": 3, "renovacion": 0, "cobro": 0},
  "ver_todo": "vencida",
  "elementos": [
    {"poliza_id": 7, "numero": "AUT-4451-08", "cliente_id": 3, "cliente": "Alberto Guzmán Latorre",
     "ramo": "Autos/Vehículos · Vehículos livianos", "tipo": "vencida", "etiqueta_tipo": "Vencida",
     "color": "red", "dias_restantes": -26,
     "detalle": "AUT-4451-08 · Autos/Vehículos · vencida hace 26 días",
     "accion": "renovar", "etiqueta_accion": "Renovar"}
  ]
}
```

Permiso `dashboard.ver`; 401 sin sesión. No incluye montos ni comisiones.

### D6 — Pantalla

El bloque conserva el marcado del prototipo. `data-testid`: `atencion`, `atencion-fila` (con
`data-tipo`), `atencion-tipo`, `atencion-accion`, `atencion-vacia`, `atencion-ver-todo`. El color
sale de la clase `red` / `amb` / `teal` (tokens del diseño). Vacío: "No tienes pendientes por
ahora" con `.empty`. Error: aviso con "Reintentar".

## Risks / Trade-offs

- **CA-3 parcial hasta HU-016**: "Renovar" abre el detalle de la póliza, no el asistente
  precargado. El cambio es de una línea cuando E6 publique la ruta.
- **Vencidas viejas al tope**: RN-1 pide las más antiguas arriba; una póliza vencida hace meses que
  nadie cerró ocupa la primera fila hasta que se renueve o se cancele.
