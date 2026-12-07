# HU-054 — La prima del anexo es un valor adicional y cuenta en la producción del mes

|  |  |
|---|---|
| **Épica** | E12 — Ajustes pedidos por AMER (02-dic) |
| **Prioridad** | Must |
| **Depende de** | HU-015 (liquidación), HU-027 (anexos), HU-033 (cuotas), HU-036 (comisiones por cobrar), HU-038 (tablero), HU-042 (exportar por fechas), HU-045 (cancelación a prorrata) |
| **Tipo** | Cambio de regla de negocio sobre una función existente + migración de datos |

## Historia

**Como** administradora de la agencia
**quiero** registrar en el anexo la prima neta **adicional** (o devuelta) con su fecha de expedición
y su fecha de inicio
**para** que la póliza conserve su prima inicial, el anexo se cobre aparte y la producción de cada
mes muestre lo que de verdad se expidió ese mes.

## Pedido textual de AMER (02-dic)

«En registrar un anexo – tener en cuenta que la prima neta que se digita ahí es un valor adicional
a la póliza inicial, que se debe descargar también cuando se baja la producción; también debe
llevar fecha de expedición y fecha de inicio. Ejemplo: la póliza inicial valió prima neta 50.000,
pero se realiza un anexo a los 5 meses y ese anexo vale 380.000; ese valor ya se cuenta en las
cifras del mes en curso que llegó el anexo.»

## Contexto

Con HU-027 la «nueva prima neta» del anexo **reemplazaba** la de la póliza: la póliza se liquidaba
de nuevo con ese valor y no quedaba rastro de cuánto valía el anexo por sí mismo ni de cuándo se
expidió. El tablero y la exportación de producción (HU-038, HU-042) leen la póliza, así que el
anexo terminaba sumando en el mes de la póliza inicial (y por el total, no por la diferencia). La
importación del sistema anterior ya trataba el anexo como un movimiento con su propia prima
(«producción total suma pólizas y anexos»), pero lo registraba sin valores precisamente por esa
diferencia.

## Criterios de aceptación

### CA-1 — Prima adicional del anexo
**CUANDO** el usuario registra un anexo con «Tipo de movimiento: Cobro adicional» y una prima neta
del anexo
**ENTONCES** el anexo se liquida por sí mismo con los porcentajes congelados de la póliza (IVA y
comisión; sin gastos de expedición), y la póliza suma esos valores: la prima, el IVA, el total a
pagar y la comisión de la póliza pasan a ser prima inicial + anexos.

Ejemplo de AMER: póliza con prima neta 50.000; anexo a los cinco meses de 380.000 → prima neta
total 430.000, el anexo con su IVA aparte.

### CA-2 — Devolución
**CUANDO** el anexo es una exclusión o retiro y se elige «Tipo de movimiento: Devolución»
**ENTONCES** la prima neta del anexo se guarda en negativo (y su IVA y comisión), la póliza resta
esos valores y la devolución no puede dejar la prima neta de la póliza en cero o menos (422 en
`prima_neta`).

### CA-3 — Fechas del anexo
**CUANDO** se registra un anexo
**ENTONCES** la **fecha de expedición** y la **fecha de inicio** son obligatorias; el inicio debe
estar dentro de la vigencia de la póliza y ambas entre los años 1900 y 2100 (422 en el campo).
La expedición es libre frente al inicio del anexo y a la expedición de la póliza (ajuste de
AMER del 06-dic, ver HU-051).

### CA-4 — Lo que se cobra
**CUANDO** el anexo tiene prima
**ENTONCES** su total queda por cobrar en las cuotas de la póliza: se reparte en las cuotas sin
abonos; si todas ya tienen abonos (póliza pagada), queda en una cuota nueva que vence 30 días
después del inicio del anexo. Una devolución rebaja las cuotas pendientes y, si ya estaba todo
pagado, deja saldo a favor (HU-033 D5).

### CA-5 — Producción del mes
**CUANDO** se consulta el tablero
**ENTONCES** «Primas del mes», «Comisiones del mes» y la serie de los últimos doce meses cuentan
la prima inicial de cada póliza en el mes de su expedición y cada anexo en el mes de **su**
expedición (las devoluciones restan). Las pólizas canceladas y sus anexos no cuentan, como antes.

### CA-6 — Exportación de producción
**CUANDO** se exporta el listado de pólizas (con o sin rango de fechas)
**ENTONCES** el archivo tiene la columna «Tipo de registro» («Póliza» o «Anexo N») y «Motivo del
anexo»; la fila de la póliza lleva sus cifras **iniciales** y cada anexo es una fila con sus fechas
(expedición e inicio del anexo) y sus cifras (prima neta, IVA, prima con IVA y total, con signo; los
gastos en 0; comisión con `comisiones.ver`). Con rango, el anexo entra si **su** fecha (de
expedición o de inicio, según «Exportar por») está en el rango, aunque la póliza no lo esté.

### CA-7 — Lo que se ve
**CUANDO** se abre una póliza con anexos que tienen prima
**ENTONCES** el resumen muestra «Prima inicial», «Anexos (+/−)» y «Prima total» (prima neta), la
tabla de anexos muestra la expedición, el inicio, el tipo de movimiento y la prima del anexo con
signo, y el diálogo explica que la prima del anexo se suma (o se resta) a la de la póliza.

### CA-8 — Cancelación a prorrata
**CUANDO** se cancela una póliza con anexos (HU-045)
**ENTONCES** la devolución sugerida prorratea la prima inicial sobre la vigencia de la póliza y la
de cada anexo sobre su propio periodo (de su inicio al fin de la vigencia).

### CA-9 — Anexos existentes
**CUANDO** se aplica la migración
**ENTONCES** cada anexo que cambió la prima queda con la diferencia (nueva − anterior) como prima
del anexo, con su IVA, total y comisión; su fecha de expedición y de inicio son la fecha que tenía;
los que no cambiaron la prima quedan sin prima. Los totales de las pólizas **no cambian**.

## Reglas de negocio

- RN-1 — La póliza guarda el **total vigente** (prima inicial + anexos) en sus campos de siempre:
  cuotas, cartera, comisiones por cobrar, por pagar a aseguradoras y cancelación siguen leyendo lo
  mismo. La **prima inicial** se obtiene restando los anexos (design D1).
- RN-2 — Los valores del anexo se liquidan una sola vez con los porcentajes congelados de la póliza
  y no se recalculan.
- RN-3 — El valor asegurado del anexo sigue siendo un **reemplazo** (nuevo valor asegurado), como en
  HU-027: no es un monto que se suma.
- RN-4 — Los anexos no llevan gastos de expedición (pregunta abierta 3).
- RN-5 — La comisión del vendedor congelada al emitir (HU-018) no cambia con el anexo (pregunta
  abierta 2).

## Datos y API

| Método | Ruta | Cambio |
|---|---|---|
| POST | `/api/polizas/{id}/anexos` | `{motivo_id, fecha_expedicion, fecha_inicio, descripcion, tipo_movimiento: "cobro"\|"devolucion", prima_neta?, valor_asegurado?}`. `fecha` se acepta como sinónimo de `fecha_inicio`. |
| GET | `/api/polizas/{id}/anexos` | Cada anexo con `fecha_expedicion`, `fecha_inicio`, `tipo_movimiento`, `prima_neta`, `valor_iva`, `prima_total`, `total_pagar` (con signo) además de lo de HU-027 |
| GET | `/api/polizas/{id}` | `anexos_valores`: prima neta y prima con IVA inicial y de los anexos (o `null` sin anexos con prima) |
| GET | `/api/dashboard/resumen` | Primas y comisiones del mes y la serie con los anexos en su mes |
| GET | `/api/exportaciones/polizas` | Columnas «Tipo de registro» y «Motivo del anexo»; filas de anexos |

Migraciones: `polizas/0019_anexo_prima_adicional` (renombra `fecha` → `fecha_inicio`, agrega
`fecha_expedicion` y los valores del anexo) y `polizas/0020_anexos_a_prima_adicional` (convierte los
anexos existentes; reversible).

## Notas de diseño

Ver `openspec/changes/archive/2026-12-02-hu-054-anexo-prima-adicional/design.md`.

## Preguntas abiertas para AMER

1. **Devoluciones.** Se implementó «Tipo de movimiento: Devolución» para exclusiones y retiros
   (la prima del anexo queda en negativo). ¿Así lo manejan, o la aseguradora expide una nota
   crédito aparte?
2. **Comisión del anexo.** Se calcula con el mismo % de la póliza sobre la prima del anexo y se
   causa con lo pagado como la de la póliza. ¿La aseguradora la paga igual? ¿El vendedor gana
   comisión sobre el anexo? Hoy la del vendedor no cambia.
3. **Gastos de expedición.** ¿Algún anexo cobra gastos de expedición? Hoy no se le suman.
4. **Anexos importados.** Los anexos del sistema anterior se importaron sin valores (sus valores
   propios quedaron guardados en el registro de origen). ¿Se deben cargar con su prima para que
   cuenten en la producción de su mes?

## Hecho cuando

- [x] Unitarias: liquidación del anexo (cobro y devolución), fechas, cuotas (incluida la póliza ya
  pagada), tablero, exportación, cancelación con anexos, migración con datos sintéticos y API
  (`apps/polizas/tests/test_anexos.py`, `test_anexos_prima_adicional.py`,
  `test_migracion_anexos.py`, `apps/tablero/tests`, `apps/exportaciones/tests`).
- [x] Vitest: diálogo (tipo de movimiento, fechas, vista previa del IVA), tabla y resumen.
- [x] E2E `e2e/specs/hu-054-anexo-prima-adicional.spec.ts` y `hu-027-anexos.spec.ts` al día.
