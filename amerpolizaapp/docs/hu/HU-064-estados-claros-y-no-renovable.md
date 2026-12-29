# HU-064 — Estados con nombre claro y estado «No renovable»

|  |  |
|---|---|
| **Épica** | E13 — Cartera y seguimiento (pedido de AMER, 28-dic) |
| **Prioridad** | Must |
| **Depende de** | HU-012 (vigencia), HU-016 (renovación), HU-033 (cobros), HU-025 (exportación) |
| **Tipo** | Ajuste de textos (parte A, hecha) y estado nuevo (parte B, pendiente de confirmación) |

## Contexto

La plataforma llama «Estado» a tres cosas distintas y AMER las confundía: encontró «Pendiente» y
«Vencida» creyendo que eran el estado de la póliza, pero eran el estado de cobro y el de las cuotas.

| Estado | Pregunta que responde | Valores | Dónde se ve |
|---|---|---|---|
| **Estado de la póliza** | ¿Está cubriendo al cliente? | Vigente, Por vencer, Vencida, Renovada, Cancelada | Listado y detalle de pólizas, exportación |
| **Estado de cobro** | ¿El cliente ya pagó la póliza? | Pagada, Pendiente, En mora, Pago comprometido | Pestaña Cobros de la póliza |
| **Estado de la cuota** | ¿Esa cuota ya se pagó? | Pagada, Parcial, Pendiente, Vencida | Plan de cuotas y Cobros → Por cobrar |

## Parte A — Nombres claros (hecha)

- Listado de pólizas: la columna «Estado» pasa a **«Estado de la póliza»** (el filtro ya se
  llamaba así).
- Detalle de la póliza: la etiqueta del estado muestra «Estado de la póliza» al pasar el mouse.
- Emisión: el campo «Estado» pasa a «Estado de la póliza».
- Plan de cuotas (pestaña Cobros) y Cobros → Por cobrar: la columna «Estado» pasa a **«Estado de la
  cuota»**.
- Exportación de pólizas: la columna «Estado» pasa a «Estado de la póliza».

## Parte B — Estado «No renovable» (hecha, decisiones de AMER del 29-dic)

**Pedido (28-dic):** las pólizas que terminan su vigencia y no necesitan renovación quedan como
«Vencida»; AMER quiere verlas como **NO RENOVABLE, en gris**, también cuando se marcan como no
renovables al crearlas.

### CA-1 — Sigue Vigente hasta que termina (decisión 2)
**CUANDO** una póliza se crea o edita como no renovable
**ENTONCES** se ve Vigente o Por vencer mientras dure su vigencia, como cualquier otra.

### CA-2 — Al terminar, No renovable en gris
**CUANDO** termina la vigencia de una póliza marcada como no renovable (sin renovar ni cancelar)
**ENTONCES** su estado es **No renovable**, en gris, en el listado, el detalle, la ficha del
cliente y la exportación. «Vencida» (rojo) queda sólo para las que había que renovar.

### CA-3 — Filtro y tablero
- Pólizas tiene el chip **«No renovables»** con su conteo; el chip «Vencidas» ya no las incluye.
- «Para hoy» del tablero cuenta como vencidas sólo las renovables.

### CA-4 — Las vencidas de antes (decisión 1, opción A)
El comando `marcar_no_renovables` marca como no renovables las pólizas Vigentes que vencieron hace
**más de 30 días** (las que ya no se pueden renovar), con su evento en la actividad. Las que
vencieron en los últimos 30 días se revisan **a mano** (el comando dice cuántas son).

```bash
docker compose exec api python manage.py marcar_no_renovables            # simulación
docker compose exec api python manage.py marcar_no_renovables --aplicar  # guarda
```

### CA-5 — Se puede corregir
**CUANDO** una póliza quedó como no renovable por error
**ENTONCES** se vuelve a marcar «Renovable» desde **Editar póliza** (HU-056) y, si venció hace 30
días o menos, se puede renovar. *(AMER no respondió esta pregunta: se aplicó la recomendación.)*

## Datos y API

- Sin migraciones: el estado se calcula con `renovable` y la fecha fin.
- `estado_vigencia` admite «No renovable»; `GET /api/polizas?estado=no_renovable`; `conteos.no_renovable`.
