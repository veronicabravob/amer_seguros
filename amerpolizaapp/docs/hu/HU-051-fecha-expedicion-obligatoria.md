# HU-051 — Fecha de expedición obligatoria al crear y renovar la póliza

|  |  |
|---|---|
| **Épica** | E12 — Ajustes pedidos por AMER (02-dic) |
| **Prioridad** | Must |
| **Depende de** | HU-014 (asistente de emisión), HU-016 (renovación), HU-039 (importar cartera), HU-048 (límites de fechas) |
| **Tipo** | Ajuste de validación en el asistente y en el API |

## Historia

**Como** asesora comercial
**quiero** que la fecha de expedición sea obligatoria al crear cada póliza
**para** que quede la fecha real de la carátula de la aseguradora y no una que el sistema supuso.

## Pedido textual de AMER (02-dic)

«Necesito que la fecha de expedición en la creación de cada póliza también sea obligatoria.»

## Ajuste pedido por AMER (06-dic, audio de WhatsApp)

«La fecha de expedición se deje modificar como hacia atrás; ejemplo, la fecha de inicio es el
30 de noviembre pero se expidió el 5 de diciembre, y hay una validación que dice que la fecha
de expedición no puede ser mayor a la fecha de inicio; dejar libre esa fecha de expedición, que
se pueda colocar cualquiera.»

Con este ajuste se retira la regla «la fecha de expedición no puede ser posterior al inicio»
(antes HU-014 RN-2) en la póliza y en el anexo (HU-054). La fecha sigue obligatoria y con año
entre 1900 y 2100. Cambio OpenSpec:
`openspec/changes/archive/2026-12-07-hu-051-expedicion-libre/`.

## Contexto

La fecha de expedición se pedía en el paso 4 «Vendedor y resumen», pero era opcional y el asistente
la llenaba solo al pasar del paso 3 (hoy, o el inicio si era anterior). Si aun así no llegaba, el
API usaba ese mismo valor y el modelo, como último recurso, el inicio − 8 días. Esa fecha alimenta
la etiqueta NUEVA del listado, el tablero, las comisiones por vendedor y la exportación por fechas,
así que una fecha supuesta distorsiona esos reportes.

## Criterios de aceptación

### CA-1 — Obligatoria y sin valor propuesto en el asistente
**CUANDO** el asesor llega al paso 4 (al emitir o al renovar)
**ENTONCES** «Fecha de expedición» aparece con asterisco y vacía; si confirma sin escribirla, el
asistente muestra «La fecha de expedición es obligatoria», se queda en el paso 4 y no crea la
póliza. Al escribirla, la póliza se crea con esa fecha.

### CA-2 — El API la exige
**CUANDO** se emite o se renueva una póliza por el API (JSON o multipart con documentos) sin
`fecha_expedicion`
**ENTONCES** responde 422 en `fecha_expedicion` con «La fecha de expedición es obligatoria» y no
crea nada (en la renovación, la póliza anterior sigue Vigente).

### CA-3 — Fecha libre frente al inicio (ajuste 06-dic)
**CUANDO** la fecha de expedición es posterior al inicio de la vigencia (inicia el 30-nov y se
expidió el 5-dic), igual o anterior
**ENTONCES** el asistente y el API la aceptan y la guardan tal cual. Sólo se rechaza un año fuera
de 1900–2100 («La fecha debe estar entre los años 1900 y 2100»).

### CA-4 — La renovación no la hereda
**CUANDO** se abre la renovación de una póliza
**ENTONCES** la propuesta no trae fecha de expedición: se captura la de la nueva carátula.

## Reglas de negocio

- RN-1 — La fecha se captura siempre; el asistente no propone «hoy» (decisión: preferimos vacía y
  obligatoria para que se revise contra la carátula; ver pregunta 1).
- RN-2 — La importación de cartera (HU-039) y los datos anteriores no cambian: la columna sigue
  admitiendo vacío y la importación completa la que falte con inicio − 8 días. El modelo conserva
  ese respaldo para altas internas que no pasan por la emisión (semilla, pruebas).
- RN-3 — La póliza no tiene edición de la fecha de expedición, así que no se puede vaciar después
  de emitida.
- RN-4 — El campo se queda en el paso 4, donde AMER lo mostró en su captura; el calendario no
  limita la fecha frente al inicio (ajuste 06-dic).
- RN-5 — (ajuste 06-dic) La expedición de la póliza y la del anexo son libres frente al inicio; el
  anexo tampoco se compara con la expedición de la póliza. La importación de cartera ya no avisa
  «Expedición posterior al inicio de vigencia».

## Datos y API

| Método | Ruta | Cambio |
|---|---|---|
| POST | `/api/polizas` y `/api/polizas/con-documentos` | `fecha_expedicion` obligatoria → 422 en `fecha_expedicion` |
| POST | `/api/polizas/{id}/renovar` y `/renovar/con-documentos` | Igual que la emisión |
| GET | `/api/polizas/{id}/renovacion` | Sin cambios: no propone la expedición |

Sin migraciones.

## Notas de diseño

Ver `openspec/changes/archive/2026-12-02-hu-051-fecha-expedicion-obligatoria/design.md`. La regla
vive en `emision.campos_faltantes`, que usan la emisión, la emisión con documentos y la renovación.

## Preguntas abiertas para AMER

1. ¿Prefieren que el campo llegue precargado con la fecha de hoy (y sólo se cambie si la carátula
   dice otra)? Hoy llega vacío para obligar a revisarla.
2. ¿Debe poder corregirse la fecha de expedición de una póliza ya emitida (con permiso y en el
   historial)? Hoy no hay edición de esa fecha.

## Hecho cuando

- [x] Unitarias: emisión sin fecha (vacía o nula), fecha capturada respetada, igual o posterior
  al inicio, año fuera de rango, API JSON y multipart, renovación por el API; anexo con
  expedición libre (`apps/polizas/tests/test_emision.py`, `test_emision_api.py`,
  `test_renovacion.py`, `test_modelo.py`, `test_anexos_prima_adicional.py`).
- [x] Vitest: el paso 4 no la propone, la exige y acepta una posterior al inicio
  (`PolizaCreatePage.test.tsx`).
- [x] E2E `e2e/specs/hu-051-fecha-expedicion.spec.ts`, un test por escenario; los recorridos de
  emisión y renovación existentes la capturan.
