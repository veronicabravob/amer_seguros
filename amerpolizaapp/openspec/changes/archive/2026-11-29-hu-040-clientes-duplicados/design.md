# Diseño — HU-040 clientes duplicados

## D1 — Llave de nombre y documento plausible

`apps/clientes/duplicados.py` reúne las reglas puras que usan la importación, el comando y el
aviso del alta: `limpiar_nombre` (puntuación sobrante al inicio y al final), `nombre_clave`
(nombre limpio sin mayúsculas, acentos, puntos ni comas, `S.A.S.` = `S A S` = `SAS`, sin un
documento escrito al final), `documento_plausible` (5 a 10 dígitos sin cero inicial, que no parece
un celular —10 dígitos que empiezan por 3— ni es el teléfono conocido, con o sin +57) y
`un_error_de_digitacion` (un dígito distinto o dos vecinos intercambiados, igual longitud).

## D2 — Reconocer al tomador por su nombre, conservadoramente

Sólo cuando el documento no se encontró. El índice por nombre tiene sólo personas; se exige un
único candidato entre el nombre del tomador y, si la fila no trae la cédula del cliente, el del
cliente. Se acepta si (a) el candidato no tiene documento, (b) uno de los documentos no es
plausible o (c) difieren por un error de digitación. En (a) el documento se completa sólo si
todas las pólizas con ese nombre dan el mismo; si no, se deja vacío y se reporta: con sólo el
Excel no se sabe cuál es el correcto, y lo fija una persona (`--documento` o la ficha).

## D3 — Unificar: borrar los absorbidos, no marcarlos

Se eligió **borrar** los absorbidos y no dejarlos «marcados como unificados»: un estado así exige
un campo nuevo, una migración y filtrarlo en listados, búsquedas, selectores, exportaciones y
notificaciones. Antes de borrar se mueven **todas** las relaciones (`Cliente._meta.related_objects`:
pólizas como tomador y asegurado, archivos, notificaciones y cualquiera futura) y la procedencia
(`RegistroImportado.objeto_id`), así que ninguna llave protegida lo impide; si aun así fallara, la
transacción entera se revierte. Lo que no cabe en el que se conserva (otro documento, otro
teléfono, el nombre con «- »…) queda en sus observaciones y la foto completa del absorbido en la
bitácora: nada se pierde. Se rechaza unir tipos distintos (salvo un absorbido sin documento),
nombres distintos, documentos válidos distintos o NIT con otra base.

## D4 — Re-importar después de unificar

La procedencia del absorbido apunta al que se conserva. Si una fila llega a un cliente de otro
tipo, con otro documento o ya escrito en la misma corrida, es una fila unificada: sólo completa
los campos vacíos y no cambia tipo, documento ni nombre. Así la importación nunca recrea el
duplicado.

## D5 — Sugerir y avisar

`--sugerir` agrupa por `nombre_clave` (sin importar el tipo) y por documento igual con otro tipo.
Un teléfono o correo cuenta como evidencia sólo si nadie más lo usa (los de la agencia se repiten
en decenas de clientes). Claro: hay evidencia y los documentos son compatibles; para empresas se
exige evidencia fuerte (mismo NIT, NIT en el nombre, mismo número con otro tipo). Ambiguo: hay
evidencia pero algo no cuadra. Homónimos: documentos válidos distintos sin otra evidencia.

El aviso del alta (`posibles-duplicados`) usa las mismas llaves y se consulta al salir de los
campos de nombre, documento, teléfono y correo; un teléfono o correo compartido por más de tres
clientes no cuenta. Es un aviso: el alta sigue siendo posible.
