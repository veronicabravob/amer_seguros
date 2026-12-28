# HU-062 — Fecha de vencimiento del SOAT en las pólizas de autos

|  |  |
|---|---|
| **Épica** | E13 — Cartera y seguimiento (pedido de AMER, 07-dic) |
| **Prioridad** | Should |
| **Depende de** | HU-026 (notificaciones y preferencias del cliente), HU-038 («Para hoy»), HU-050 (riesgos) |
| **Tipo** | Funcionalidad nueva |
| **Estado** | **Pendiente de confirmación de AMER** (ver «Preguntas para AMER») |

## Historia

**Como** asesor de AMER
**quiero** registrar la fecha de vencimiento del SOAT del vehículo asegurado en una póliza de autos
**para** recordarle al cliente que lo renueve y ofrecerle venderlo.

## Pedido (07-dic)

«Revisar las pólizas de automóviles: colocar la fecha de vencimiento del SOAT.»

## Qué hay hoy

- La ficha del cliente ya tiene la preferencia **«Avisar SOAT / tecnomecánica por vencer»**
  (HU-026), pero **no hay dónde guardar la fecha**: la preferencia no hace nada.
- La póliza individual de autos guarda el vehículo en el campo de texto «Riesgo». La placa como
  campo existe sólo en los riesgos de pólizas colectivas (HU-050).

## Criterios de aceptación

### CA-1 — Campos en la póliza de autos
**CUANDO** la póliza es del ramo Autos/Vehículos
**ENTONCES** en la emisión y en la edición aparecen **Placa** y **Vencimiento del SOAT** (opcionales).
En las colectivas de autos, el vencimiento del SOAT va en cada vehículo (riesgo).

### CA-2 — Seguimiento
- «Para hoy» muestra los SOAT que vencen en los **próximos 30 días** y los vencidos (hasta 30
  días).
- La lista de pólizas tiene el filtro «SOAT por vencer».

### CA-3 — Aviso al cliente
Si el cliente tiene encendida la preferencia «SOAT por vencer», entra en los recordatorios (por
correo automático o con el botón de WhatsApp de HU-060), con su propia plantilla.

### CA-4 — Renovado
«Actualizar SOAT» registra la nueva fecha de vencimiento (normalmente un año después) y queda en la
actividad de la póliza.

### CA-5 — Exportación
La exportación de pólizas incluye «Placa» y «Vencimiento SOAT».

## Datos (borrador)

`Poliza.placa` y `Poliza.vencimiento_soat`; `RiesgoPoliza.vencimiento_soat`.

## Preguntas para AMER

- **P-1** — ¿AMER vende el SOAT, o sólo quiere recordarlo para ofrecerlo? (Si lo vende, ¿se registra
  como póliza aparte?)
- **P-2** — ¿Incluimos también la **revisión técnico-mecánica**? (La preferencia del cliente ya la
  menciona.) *(Supuesto: sí, con su propia fecha.)*
- **P-3** — ¿Con cuántos días de anticipación quieren el aviso? *(Supuesto: 30.)*
- **P-4** — ¿La placa la cargamos como campo propio en las pólizas individuales de autos?
  *(Supuesto: sí; las ya cargadas se pueden completar al editarlas.)*
