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

## Parte B — Estado «No renovable» (pendiente de confirmación)

**Pedido (28-dic):** las pólizas que terminan su vigencia y no necesitan renovación quedan como
«Vencida»; AMER quiere verlas como **NO RENOVABLE, en gris**, también cuando se marcan como no
renovables al crearlas.

**Propuesta:**
- Una póliza marcada «No renovable» que termina su vigencia muestra **No renovable (gris)** en lugar
  de Vencida (rojo). «Vencida» queda sólo para las que había que renovar y no se renovaron.
- Filtro «No renovable» en Pólizas. Estas pólizas salen de los avisos y de las renovaciones
  pendientes.

**Preguntas:**
1. ¿Pasar a No renovable **todas** las vencidas actuales o sólo las que vencieron hace más de 30 días
   (las que ya no se pueden renovar)? *(Recomendado: más de 30 días.)*
2. Marcada como no renovable al crearla, ¿se ve «No renovable» desde el inicio o sigue «Vigente»
   hasta que termina? *(Recomendado: Vigente hasta que termina.)*
3. ¿Se puede volver a «Renovable» desde Editar póliza? *(Recomendado: sí.)*
