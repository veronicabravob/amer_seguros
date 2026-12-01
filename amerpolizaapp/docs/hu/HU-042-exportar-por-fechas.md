# HU-042 — Exportar pólizas por rango de fechas con primas sin IVA y ramo principal

|  |  |
|---|---|
| **Épica** | E11 — Ajustes pedidos por AMER (30-nov) |
| **Prioridad** | Must |
| **Depende de** | HU-025 (exportar listados), HU-015 (liquidación guardada), HU-005 (ramo principal) |
| **Tipo** | Mejora de la exportación existente |

## Historia

**Como** persona de la agencia que saca las cifras del mes
**quiero** exportar las pólizas de un rango de fechas con la prima neta antes de IVA y el ramo principal
**para** trabajar la producción en Excel con las cifras que usamos internamente.

## Contexto

Pedido textual del documento de comentarios de AMER (30-nov): «PARA DESCARGAR CIFRAS – Que en la
opción de exportar nos deje exportar por fecha. Ejemplo 01/11/2026 – 30/11/2026». «Al exportar la
base que se baje la prima neta antes de IVA, que es la que manejamos nosotros para cosas internas.
Si se puede dejar la prima neta y prima con IVA también». «Al exportar base se deje también
descargar el ramo principal».

Hasta ahora el botón «Exportar» del listado de pólizas exportaba lo filtrado o lo seleccionado
(HU-025) con una sola cifra: «Prima anual (IVA incluido)».

## Criterios de aceptación

### CA-1 — Producción del mes
**CUANDO** el usuario exporta lo filtrado con «Desde» 01/11/2026 y «Hasta» 30/11/2026 sin cambiar la fecha
**ENTONCES** el archivo trae sólo las pólizas **expedidas** entre esas dos fechas, ambas incluidas.

### CA-2 — Por inicio de vigencia y combinado con los filtros
**CUANDO** el listado está filtrado (búsqueda, chip, aseguradora, ramo, documentos) y el usuario elige «Exportar por: Inicio de vigencia» con un rango
**ENTONCES** el archivo trae sólo las pólizas del filtro cuyo inicio de vigencia cae en el rango.
Con un solo extremo el rango queda abierto (desde una fecha o hasta una fecha).

### CA-3 — Fecha inicial posterior a la final
**CUANDO** «Desde» es posterior a «Hasta»
**ENTONCES** el diálogo muestra «La fecha inicial no puede ser posterior a la final» y no deja descargar (el API responde 422 en `desde`).

### CA-4 — Ninguna póliza en el rango
**CUANDO** ninguna póliza del filtro cae en el rango
**ENTONCES** se muestra «No hay registros para exportar» y no se descarga nada.

### CA-5 — Nombre del archivo con el rango
**CUANDO** se usa un rango
**ENTONCES** el archivo se llama `polizas-expedidas-2026-11-01-a-2026-11-30.xlsx` (o `polizas-inicio-…`,
`…-desde-<fecha>`, `…-hasta-<fecha>`). Sin rango sigue `polizas-<hoy>.xlsx`.

### CA-6 — Cifras y ramo principal
**CUANDO** se exportan pólizas (con o sin rango, filtro o selección)
**ENTONCES** el archivo trae además «Ramo principal», «Fecha de expedición», «Prima neta (antes de IVA)»,
«Gastos de expedición», «IVA», «Prima con IVA» y «Total a pagar», con los valores guardados en la
póliza, y en cada fila prima neta + IVA = prima con IVA.

### CA-7 — Comisiones según rol
**CUANDO** exporta un usuario sin `comisiones.ver`
**ENTONCES** el archivo no trae «% comisión» ni «Comisión» (como en HU-025); con el permiso van al final.

### CA-8 — Clientes por fecha de alta
**CUANDO** el usuario exporta lo filtrado del listado de clientes con «Desde» 01/11/2026 y «Hasta» 30/11/2026
**ENTONCES** el archivo trae sólo los clientes del filtro dados de alta entre esas fechas (día de
Colombia, ambos incluidos), con la columna «Fecha de alta», y se llama
`clientes-alta-2026-11-01-a-2026-11-30.csv`. Las mismas reglas que en pólizas: desde > hasta no deja
descargar (422 en `desde`), sin clientes en el rango avisa, la selección ignora el rango y la
auditoría guarda el rango.

## Reglas de negocio

- RN-1 — Por omisión el rango aplica a la **fecha de expedición** (la producción del mes, la misma
  que usa la consulta por periodo de comisiones). Opción: inicio de vigencia.
- RN-1b — En clientes el rango aplica a la **fecha de alta** (`creado_en`, en la hora de Colombia),
  la única fecha que se ofrece.
- RN-2 — El rango sólo aplica al exportar **lo filtrado**; al exportar la selección se exporta
  exactamente lo seleccionado y el diálogo no ofrece fechas.
- RN-3 — «IVA» es el IVA **de la prima** (`prima con IVA − prima neta`). El IVA de los gastos de
  expedición queda dentro de «Total a pagar» (prima neta + gastos + IVA de prima y gastos).
- RN-4 — La auditoría de la exportación guarda el rango (`desde`, `hasta`, `fecha`) con los filtros.
- RN-5 — Sigue el límite de 5 000 registros por exportación (HU-025 RN-2).

## Columnas de la exportación de pólizas

Nº de póliza · Riesgo · Cliente · Documento · Aseguradora · **Ramo principal** · Ramo ·
**Fecha de expedición** · **Prima neta (antes de IVA)** · **Gastos de expedición** · **IVA** ·
**Prima con IVA** · **Total a pagar** · Inicio de vigencia · Fin de vigencia · Estado · Días ·
(% comisión · Comisión, sólo con `comisiones.ver`).

## Columnas de la exportación de clientes

Las del listado (Cliente · Tipo · Tipo de documento · Documento · Teléfono · Correo · Ciudad ·
Pólizas · Estado) más **Fecha de alta** al final.

## Notas de diseño

- El rango viaja dentro de `filtros` (`desde`, `hasta`, `fecha`) en `POST /api/exportar/polizas`;
  el servicio lo separa porque el listado no lo conoce. Ver `design.md` del cambio (D1–D8) y el
  de `hu-042-exportar-clientes-por-fechas` (D9).
- **Fecha de alta del cliente (D9):** el único campo de fecha de creación es `creado_en`
  (`ModeloAuditable`); la importación del sistema anterior le pone la fecha de creación original
  (`fijar_creado_en`), así que sirve también para los clientes migrados. Se filtra por el día en
  Colombia (`creado_en__date`). No se ofrece «fecha en que pasó de Prospecto a Cliente» porque no
  se guarda; la fecha de nacimiento no es una fecha de alta. En clientes el selector «Exportar por»
  se muestra deshabilitado con su única opción, para que se lea igual que en pólizas.
- «Prima anual (IVA incluido)» se **renombró** «Prima con IVA» (mismo valor) para no tener la
  misma cifra dos veces (AMER confirmó que no tiene plantillas atadas al título anterior).
- Las columnas de cifras **no** se agregan al listado en pantalla: el listado es para operar y ya
  tiene ocho columnas; las cifras son para el análisis en Excel (D5).
- El diálogo no sabe cuántas pólizas caen en el rango (el total del listado es sin rango), así que
  con fechas el alcance no da el número; si no hay ninguna, lo dice el aviso de CA-4 (D7).
- Los campos de fecha son `input type="date"` como en el resto de la app (dd/mm/aaaa con el
  navegador en español) y el texto del alcance muestra el rango en dd/mm/aaaa.

## Datos y API (Django Ninja)

| Método | Ruta | Cambio |
|---|---|---|
| POST | `/api/exportar/polizas` | `filtros.desde`, `filtros.hasta` (ISO), `filtros.fecha` (`expedicion` \| `inicio`) |
| POST | `/api/exportar/clientes` | `filtros.desde`, `filtros.hasta` (ISO), `filtros.fecha` (sólo `alta`, por omisión) |

## Preguntas abiertas para AMER

Respondidas por AMER el 30-nov:
- **IVA:** lo que necesitan es prima neta y prima con IVA; la columna «IVA» sola puede quedarse
  (no estorba). Se deja como está.
- **Fecha del rango:** les sirven las dos y a veces necesitan ambas; se deja el selector
  «Exportar por» (fecha de expedición o fecha de inicio de vigencia) al momento de exportar.
- **Rango en clientes:** sí; se agregó a la exportación de clientes por fecha de alta (CA-8).
- **Plantillas con «Prima anual (IVA incluido)»:** no tienen; el renombre a «Prima con IVA» queda.

Siguen abiertas:

1. ¿Quieren además el rango como filtro del listado en pantalla (pólizas o clientes)? Hoy está sólo
   en la exportación.

## Hecho cuando

- [x] Unitarias del rango, del nombre del archivo, de las columnas y de la auditoría
      (`api/apps/exportaciones/tests/test_exportar_por_fechas.py`) y del diálogo (Vitest).
- [x] E2E `e2e/specs/hu-042-exportar-por-fechas.spec.ts`: un `test()` por escenario de la spec
      (incluido CA-8 de clientes).
