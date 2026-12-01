# Diseño — HU-048 validación de campos y límites de entrada

## D1 — Defensa en capas, no un solo filtro

1. **Esquema Ninja** (primera barrera): mismos límites que el modelo. Lo verifica
   `apps/core/tests/test_limites_esquemas.py` con una lista explícita de pares esquema → modelo
   (no se infiere: los nombres de esquema y modelo no siempre coinciden y hay campos renombrados).
2. **Modelo** (`full_clean` en `guardar`): validadores de fecha (`apps/core/limites.py`) y el
   límite de observaciones; las columnas normalizadas se recortan en `_normalizar_campos()`.
3. **Manejador global**: lo que aun así llegue a la base (`DataError`) o desborde (`OverflowError`,
   `InvalidOperation`) es 422, no 500. Al log va la ruta y el tipo de error, nunca `str(exc)`:
   PostgreSQL incluye el valor (p. ej. un documento) en el mensaje.

## D2 — Opciones: `Literal` salvo donde el servicio ya da un mensaje por campo

`GestionIn.canal/resultado`, `PagoIn.medio/recibido_por`, `PolizaIn.tipo_colectivo` y
`criterio_agrupacion` pasan a `Literal` con las opciones del modelo **más `""`**: el vacío sigue
llegando al servicio, que responde el 422 con `campo` («Elige un canal…») o toma el valor por
omisión. `GiroIn.medio` y `PagoComisionIn.medio` siguen como `str` con `max_length=20`: su servicio
ya responde un 422 por campo que el formulario muestra junto al campo (excepción listada en la
prueba). Los porcentajes de aseguradoras y ramos sólo acotan dígitos (5, 2) en el esquema: el
rango 0–100 lo valida el modelo con el mensaje por campo que ya muestran esos formularios.
`AseguradoraIn.nit` se queda en 30: se acepta con espacios y se normaliza a 13 (el formato lo
valida el servicio). Excepción documentada.

## D3 — Cartera: un *savepoint* por póliza

`ajustar_listada` y `marcar_pagada` ya eran `@transaction.atomic`; dentro de la transacción de la
importación eso es un *savepoint*. `_aislada` captura `ValidationError`, `DatabaseError`,
`ArithmeticError` y `ValueError`: el *savepoint* ya se revirtió, la póliza queda en el reporte
(sin el texto del motor), sus contadores se restauran y la corrida sigue. En PostgreSQL esto evita
además que la transacción quede abortada (antes, cualquier error dejaba inservible el resto).

## D4 — Identificadores largos: comienzo + huella

Recortar el `IDENTIFICADOR` a 120 podía juntar dos filas distintas con el mismo comienzo bajo la
restricción única (`fuente`, `identificador`). `clave_de_origen` deja los primeros 103 caracteres,
`~` y 16 hexadecimales del SHA-1 del texto completo: 120, único y estable entre corridas. Lo usan
todas las lecturas y escrituras (`registrar_origen`, `objeto_de_origen`, archivos y la limpieza de
procedencias viejas de la cartera).

## D5 — Número de póliza: reportar, no recortar

Un número recortado podría coincidir con el de otra póliza de la misma aseguradora. Con más de 40
caracteres, o si el sufijo « (n)» de un repetido no cabe, la fila se reporta como error y se
revisa a mano.

## D6 — Columnas normalizadas: recortar

`ajustar_normalizados(instancia)` recorta toda columna `*normalizad*` a su `max_length` al final de
`_normalizar_campos()`. Ensanchar las columnas no garantiza nada (cualquier ancho se puede
superar) y obligaría a migraciones; perder la cola de un texto de 120 caracteres en la búsqueda es
aceptable. La prueba recorre `apps.get_models()`: un modelo nuevo con columna normalizada queda
cubierto sin tocarla.

## D7 — Límites del frontend

`app/src/data/limites.ts` reúne los límites de los formularios y **se genera**:
`manage.py limites_frontend` lee los `max_length` de los esquemas de entrada reales (lo que admite
el API, con los nombres de campo del API) y escribe el archivo. Una prueba de pytest falla si el
archivo no coincide con lo que generaría (un límite del backend no cambia sin el del frontend), y
`--revisar` hace lo mismo desde la consola. No se lee el OpenAPI en tiempo de ejecución: en
producción no se publica. Los formularios sólo ganan atributos (`maxLength`, `max`, `min`):
cambios mínimos para integrarse con las ramas que tocan las mismas pantallas.
