# HU-062 — Fecha de vencimiento del SOAT en las pólizas de autos

|  |  |
|---|---|
| **Épica** | E13 — Cartera y seguimiento (pedido de AMER, 07-dic) |
| **Prioridad** | Should |
| **Depende de** | HU-026 (notificaciones y preferencias del cliente), HU-038 («Para hoy»), HU-050 (riesgos) |
| **Tipo** | Funcionalidad nueva |
| **Estado** | **Confirmada por AMER (29-dic)** — ver «Respuestas de AMER» |

## Historia

**Como** asesor de AMER
**quiero** registrar la fecha de vencimiento del SOAT del vehículo asegurado en una póliza de autos
**para** recordarle al cliente que se le vence y venderle el SOAT nuevo (AMER vende SOAT).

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
- **Aviso del mes siguiente:** en la última semana de cada mes, «Para hoy» muestra «SOAT que vencen
  el mes siguiente» (p. ej. el 28-dic, todos los de enero) para hacer todos los recordatorios.
- **Aviso semanal:** cada semana, «Para hoy» muestra los SOAT que vencen **esa semana**, para
  volver a recordarles a esos clientes.
- La lista de pólizas tiene el filtro «SOAT por vencer» (este mes / mes siguiente / esta semana).
- **No** se registra la revisión técnico-mecánica.

### CA-3 — Aviso al cliente
Si el cliente tiene encendida la preferencia «SOAT por vencer», entra en los recordatorios (por
correo automático o con el botón de WhatsApp de HU-060), con su propia plantilla: un primer
recordatorio con la lista del mes siguiente y otro la semana en que vence. La preferencia del
cliente pasa a llamarse «Avisar SOAT por vencer» (sin tecnomecánica).

### CA-4 — Renovado
«Actualizar SOAT» registra la nueva fecha de vencimiento (normalmente un año después) y queda en la
actividad de la póliza.

### CA-5 — Exportación
La exportación de pólizas incluye «Placa» y «Vencimiento SOAT».

## Datos (borrador)

`Poliza.placa` y `Poliza.vencimiento_soat`; `RiesgoPoliza.vencimiento_soat`.

## Respuestas de AMER (29-dic)

- **P-1** — **AMER vende SOAT**; se recuerda el vencimiento para ofrecerlo y venderlo, y dar mejor
  servicio. *(Supuesto: el SOAT vendido se registra como una póliza más, de ramo SOAT, como hoy.)*
- **P-2** — **No** se incluye la revisión técnico-mecánica.
- **P-3** — Primer aviso al cerrar el mes actual con todos los del mes siguiente, y un recordatorio
  cada semana para los que vencen esa semana (CA-2).
- **P-4** — No se preguntó en el cuestionario. *(Supuesto: placa como campo propio en las pólizas
  individuales de autos; las ya cargadas se completan al editarlas.)*
