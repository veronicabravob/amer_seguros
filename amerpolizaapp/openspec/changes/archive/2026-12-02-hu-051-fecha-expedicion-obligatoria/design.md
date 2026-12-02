# Diseño — HU-051 fecha de expedición obligatoria

## D1 — Vacía y obligatoria, sin «hoy» por omisión

El asistente proponía hoy (o el inicio) al pasar del paso 3 al 4; casi siempre se dejaba así. AMER
pide que se capture a conciencia: la carátula de la aseguradora trae la fecha real y puede ser
anterior a hoy. Se quita el autollenado y el campo llega vacío; un valor por omisión volvería a
producir fechas que nadie revisó. Queda como pregunta abierta si AMER prefiere «hoy» precargado.

El borrador guarda lo escrito tal cual: si la persona ya la había escrito, al retomar sigue ahí; si
no, el paso 4 la pide al confirmar (no al avanzar, porque es el último paso).

## D2 — Dónde vive la regla

`emision.campos_faltantes` (el servicio que usan la emisión, la emisión con documentos y la
renovación) la exige con su mensaje propio («La fecha de expedición es obligatoria», no el genérico
«Este campo es obligatorio») y aplica el límite de años de HU-048 (1900–2100), que la columna de la
póliza no tiene como validador. `Poliza.clean` sigue validando «no posterior al inicio».

## D3 — El respaldo de inicio − 8 días se queda para lo que no es emisión

`Poliza._normalizar_campos` sigue completando la expedición vacía con inicio − 8 días. Ya no la
alcanza ninguna emisión ni renovación (llegan con fecha o se rechazan), pero la usan la semilla, las
fábricas de pruebas y altas internas; la importación de cartera (HU-039) tiene su propio cálculo
equivalente y no cambia. La columna sigue `null=True` para no tocar datos existentes: sin migración.

## D4 — Se deja en el paso 4

La captura de AMER la muestra en «Vendedor y resumen», junto al resumen que se revisa antes de
guardar. Moverla al paso 2 (junto a la vigencia) sería más «lógico» pero cambiaría el asistente que
AMER ya conoce y los recorridos E2E; no hay una razón fuerte. El `max` del calendario es el inicio
de la vigencia capturado en el paso 2.

## D5 — Renovación

La propuesta de renovación no trae expedición (no se hereda: es la de la nueva carátula). El
asistente en modo renovación llega al paso 4 con el campo vacío y la exige igual que la emisión.
