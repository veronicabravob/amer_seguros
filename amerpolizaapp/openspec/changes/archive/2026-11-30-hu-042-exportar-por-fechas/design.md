# Diseño — HU-042 exportar por fechas

## Context

La exportación de HU-025 (`apps/exportaciones`) recibe `formato`, `ids` y `filtros` (los del
listado) y arma el archivo con `columnas.columnas(modulo, usuario)`. El diálogo
(`DialogoExportar`) muestra cuántos registros se exportan con el total del listado. La póliza
guarda la liquidación de HU-015: `prima_neta`, `gastos_expedicion`, `valor_iva` (IVA de la prima
más el de los gastos), `prima_total` (= prima neta + IVA de la prima, **sin** gastos) y
`total_pagar` (= prima neta + gastos + IVA). `fecha_expedicion` siempre queda llena (si no llega,
el modelo la deriva del inicio).

## Goals / Non-Goals

**Goals:** acotar la exportación de pólizas por un rango de fechas, combinable con los filtros;
exportar las cifras sin IVA y el ramo principal; nombre del archivo con el rango.

**Non-Goals:** filtrar el listado en pantalla por fechas; exportar clientes por fechas;
exportaciones grandes en segundo plano (sigue el límite de 5 000 de HU-025).

## Decisions

### D1 — El rango viaja dentro de `filtros`

`filtros.desde`, `filtros.hasta` (fechas ISO) y `filtros.fecha` (`expedicion` | `inicio`, por
omisión `expedicion`). Así hereda la semántica de HU-025: con `ids` (selección) se ignoran como el
resto de los filtros, y la auditoría los guarda sin código nuevo. El servicio los separa antes de
llamar a `polizas.Filtros` (el listado no los conoce) y los aplica sobre la consulta con ambos
extremos incluidos. `fecha` sin `desde` ni `hasta` no filtra nada ni se audita.

Alternativa descartada: un parámetro `rango` aparte. Obligaba a decidir de nuevo qué pasa con la
selección y a auditarlo por separado.

### D2 — Por omisión, fecha de expedición

Las «cifras del mes» de la agencia son la producción: lo expedido en el mes (la misma fecha que
usa la consulta por periodo de comisiones de HU-018). Inicio de vigencia queda como opción.

### D3 — `desde > hasta` es 422

Es un error de formato de la entrada, no una regla de negocio: `ValidationError` en `desde` con
«La fecha inicial no puede ser posterior a la final» (el mismo texto del periodo de comisiones).
El diálogo lo valida antes y deshabilita «Descargar».

### D4 — Columnas de cifras

Orden de pólizas: Nº de póliza, Riesgo, Cliente, Documento, Aseguradora, **Ramo principal**, Ramo,
**Fecha de expedición**, **Prima neta (antes de IVA)**, **Gastos de expedición**, **IVA**,
**Prima con IVA**, **Total a pagar**, Inicio de vigencia, Fin de vigencia, Estado, Días y, con
`comisiones.ver`, % comisión y Comisión al final (como hoy).

- «IVA» es el **IVA de la prima** (`prima_total − prima_neta`), para que se lea
  `Prima neta + IVA = Prima con IVA`. El IVA de los gastos queda dentro de «Total a pagar»
  (`prima neta + gastos + IVA de prima y gastos`). Queda como pregunta abierta en la HU por si
  AMER prefiere el IVA total.
- «Prima anual (IVA incluido)» se renombra «Prima con IVA»: es el mismo valor y tenerlo dos veces
  confundiría. Ninguna prueba E2E ni integración depende del título anterior.
- «Fecha de expedición» se agrega porque es la fecha por la que se filtra por omisión.
- «Ramo» sigue siendo «Principal · Subramo» y «Ramo principal» es sólo la línea, para agrupar.

### D5 — Las columnas de cifras no van al listado en pantalla

`columnas.py` decía «las del listado en pantalla». El listado ya tiene ocho columnas y es para
operar (vigencia, estado); las cifras son para el análisis en Excel. Nueva regla: la exportación
de pólizas lleva las columnas del listado **más** las de cifras de HU-042. CA-1 de HU-025 se
sigue cumpliendo para los registros (lo filtrado) y para el orden de las columnas comunes.

### D6 — Nombre del archivo con el rango

`polizas-<expedidas|inicio>-<desde>-a-<hasta>.<ext>`; con un solo extremo
`polizas-expedidas-desde-<desde>` o `polizas-expedidas-hasta-<hasta>`. Sin rango, el de HU-025.
La fecha de generación se omite cuando hay rango: el rango es lo que identifica el archivo.

### D7 — El diálogo no sabe cuántas pólizas caen en el rango

El total que conoce el listado es sin rango. Con rango, el alcance dice «Se exportarán las
pólizas del filtro actual expedidas entre el 01/11/2026 y el 30/11/2026» sin número; si no hay
ninguna, el API responde 409 `exportacion_vacia` y el diálogo lo muestra sin descargar. Pedir el
conteo al API por cada cambio de fecha no compensa. El rango sólo se ofrece al exportar lo
filtrado (no la selección) y sólo en pólizas.

### D8 — Fechas en dd/mm/aaaa

Los campos son `input type="date"` como el resto de la app (el navegador en español los muestra
dd/mm/aaaa); el texto del alcance formatea el rango con `fechaIso` (dd/mm/aaaa).

## Risks / Trade-offs

- [Pólizas migradas con cifras en cero] → se exportan en 0; no se inventan valores.
- [Renombrar la columna de prima] → quien tenga una plantilla de Excel atada al título anterior
  debe ajustarla; se anota en la HU.
