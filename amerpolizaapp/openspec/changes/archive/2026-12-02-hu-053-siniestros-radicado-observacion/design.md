# Diseño — HU-053 número de radicado y observación del siniestro

## D1 — Una observación editable con historial, no una bitácora de notas

AMER pidió «una columna» de observación para escribir qué ha pasado. Se modela como un texto del
siniestro (lo último que se sabe, que es lo que cabe en una columna) y cada cambio guarda el valor
anterior y el nuevo en `EdicionSiniestro`. Así la columna muestra el estado actual y el diálogo la
historia completa. Si AMER prefiere un registro de notas que sólo se agregan (como la bitácora de
cobro, HU-029), `EdicionSiniestro` ya tiene los datos para mostrarlo así (pregunta abierta).

## D2 — Traza inmutable y en la actividad

`EdicionSiniestro` hereda de `RegistroInmutable` (no se edita ni se borra, como
`CambioEstadoSiniestro`). Además se escribe un evento `editar` de tipo `siniestro` con
`cambios: {"Número de radicado"|"Observación": {antes, despues}}`, que el historial de la póliza
(HU-030) muestra sin cambios en su código. Un `PATCH` sin cambios no escribe nada.

## D3 — Validación

Radicado: espacios a los lados y repetidos fuera, hasta 40 (422 en `numero_radicado`); vacío lo
quita (queda en la traza). Observación: sólo se recortan los extremos (se conservan los saltos de
línea), hasta 2000 (422 en `observacion`); el modelo tiene además el validador de largo (HU-048) y
los esquemas declaran los mismos límites (verificado por la prueba esquema → modelo).

## D4 — Permisos

Leer: `polizas.ver` (como el resto del expediente). Cambiar: `polizas.editar` + `exigir_edicion`
(el Asesor comercial, sólo en sus pólizas), igual que registrar y cambiar el estado. Sin permiso el
botón de la fila abre el diálogo en modo consulta.

## D5 — Nota al cambiar el estado

El cambio de estado es un selector que actúa al elegir; agregarle una nota obligaría a un diálogo
en cada cambio. Se deja fuera: la observación de la gestión cubre la necesidad y su historial
muestra la secuencia junto a la traza de estados.
