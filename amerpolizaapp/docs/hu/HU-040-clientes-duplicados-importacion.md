# HU-040 — Clientes duplicados en la importación y unificación

|  |  |
|---|---|
| **Épica** | E2 — Clientes |
| **Prioridad** | Must (reporte del cliente: un cliente aparece repetido y uno con «- » en el nombre) |
| **Depende de** | HU-008 a HU-011, la importación del sistema anterior (`importar_excel`) |
| **Tipo** | Corrección de la migración + herramienta de unificación + aviso en el alta |

## Historia

**Como** persona de la agencia
**quiero** que cada cliente aparezca una sola vez
**para** ver todas sus pólizas juntas y no crear el mismo cliente dos veces.

## Contexto

En la migración, el tomador de una póliza se buscaba sólo por documento. Cuando el cliente del
listado no tenía documento, el origen puso el teléfono en la columna del documento o escribió el
documento con dos dígitos intercambiados, se creaba otro cliente desde la póliza, con el nombre tal
cual (p. ej. «- NOMBRE APELLIDO»). En el listado también había la misma empresa con el NIT escrito
en el nombre o con el NIT mal escrito. Dos empresas con el mismo nombre y NIT distintos sí son
distintas y no se tocan.

## Criterios de aceptación

### CA-1 — Nombres limpios
**CUANDO** el origen trae un nombre con puntuación sobrante al inicio o al final («- », «. », «* »)
**ENTONCES** se importa sin ella (el punto de una sigla como `S.A.S.` se respeta) y el reporte lo anota.

### CA-2 — El tomador que ya está no se repite
**CUANDO** el documento del tomador de una póliza no está, pero su nombre limpio (o el del cliente, si la fila no trae su cédula) es el de **un único** cliente persona, y
(a) ese cliente no tiene documento, (b) uno de los documentos no es una cédula (p. ej. es el teléfono) o (c) difieren en un dígito o en dos vecinos intercambiados
**ENTONCES** la póliza queda en ese cliente y el reporte anota la regla. En (a) el documento se completa sólo si todas sus pólizas dan el mismo; si no, queda vacío y se reporta (lo confirma una persona).

### CA-3 — Lo que no se une
**CUANDO** son empresas o NIT, o dos personas con el mismo nombre y documentos válidos distintos, o el nombre es de varios clientes
**ENTONCES** no se unen por nombre y el reporte lo anota.

### CA-4 — El listado sin repetidos
**CUANDO** el listado trae al mismo cliente dos veces con el mismo nombre y una de las filas no tiene documento, tiene su teléfono como documento, tiene el NIT en el nombre o tiene el NIT mal escrito
**ENTONCES** queda un solo cliente (el de documento válido) y el reporte lo anota.

### CA-5 — Unificar clientes
**CUANDO** se corre `unificar_clientes --conservar <id> --absorber <id>... [--documento <doc>] [--aplicar]`
**ENTONCES** sin `--aplicar` sólo simula; con él, en una transacción, el que se conserva recibe las pólizas (como tomador y asegurado), archivos, notificaciones y la procedencia de la importación de los otros, completa sus campos vacíos, guarda en observaciones lo distinto (otros documentos, teléfonos, nombres), queda la bitácora en todos y los absorbidos se borran. `--documento` fija el documento confirmado. Repetirlo es seguro.

### CA-6 — Unificar sin perder datos
**CUANDO** los clientes son de tipo distinto (salvo un absorbido sin documento), tienen nombres distintos, documentos válidos distintos o NIT de otra base
**ENTONCES** el comando se niega y no cambia nada.

### CA-7 — Sugerencias
**CUANDO** se corre `unificar_clientes --sugerir`
**ENTONCES** lista sin cambiar nada los grupos claros (con el comando sugerido), ambiguos y homónimos con su evidencia, y los nombres con puntuación sobrante. Un teléfono o correo de la agencia (compartido por muchos clientes) no es evidencia.

### CA-8 — Re-importar después de unificar
**CUANDO** se vuelve a importar el mismo origen
**ENTONCES** no se crea ningún cliente y el que se conserva mantiene su documento, tipo y nombre.

### CA-9 — Aviso al crear un cliente
**CUANDO** en el alta se escriben nombre, documento, teléfono o correo que coinciden con un cliente registrado (también el mismo número con otro tipo de documento, o un documento casi igual con el mismo nombre)
**ENTONCES** el formulario muestra «Este cliente podría estar ya registrado» con enlace a la ficha de cada uno y el motivo; el usuario puede crear el cliente igual.

## Notas de diseño

- Los absorbidos se **borran** (no se marcan): todas sus relaciones se mueven antes, nada protegido
  lo impide y no hace falta un estado nuevo que filtrar en cada pantalla. Su foto queda en la
  bitácora y lo distinto en las observaciones del que se conserva. Ver `design.md` del cambio.
- Reglas puras en `api/apps/clientes/duplicados.py`; importación en
  `api/apps/importacion/clientes.py`; comando en `api/apps/clientes/management/commands/`.

## Verificación con la base real (copia)

`--sugerir` halló 4 grupos claros (5 registros de más), 0 ambiguos y 1 par de homónimos (dos
empresas con el mismo nombre y NIT distintos, que no se unen). Se unificaron los 4 grupos: los
clientes pasaron de 584 a 579, todas las pólizas siguen con tomador, no quedan nombres con «- » y
Por cobrar no cambió (53 pólizas, 75 cuotas). Una nueva importación en simulación no crea clientes.
