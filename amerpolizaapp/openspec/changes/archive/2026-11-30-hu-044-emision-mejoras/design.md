# Diseño — HU-044 emisión: contrato, número único, cliente nuevo y observaciones

## D1 — El Contrato es un tipo exigible, no exigido por omisión

`TipoDocumentoPoliza` gana `CONTRATO = "contrato"` entre Cédula y Otro, y entra en
`DOCUMENTOS_EXIGIBLES`. Así una línea como Cumplimiento puede marcarlo obligatorio desde
Configuración → Ramos principales sin otra migración; ninguna línea lo exige al instalar (la
migración de datos de HU-032 no se toca y la lista de cada línea no cambia).

En el asistente, `DocumentosObligatorios` sigue mostrando los que exige la línea; si la línea no
exige el contrato, aparece una sección «Documentos adicionales» con el Contrato opcional. El
multipart de emisión y renovación acepta `documento_contrato`: `documentos.verificar` valida todo
archivo recibido (exigido o no) y `documentos.adjuntar` guarda cualquier tipo exigible recibido,
así que el contrato opcional no necesita lógica aparte. El contrato **no** es heredable en la
renovación (`HEREDABLES` sigue siendo tarjeta y cédula): un contrato suele cambiar con cada
vigencia (pregunta abierta para AMER). La importación de archivos deduce «Contrato» por la palabra
«contrato» en el nombre, después de tarjeta, propiedad y cédula.

El cambio de `choices` de `ArchivoPoliza.tipo_documento` va en la migración `0014`.

## D2 — Número único global por servicio; la restricción de la base sigue por aseguradora

`emision.poliza_con_numero(numero)` busca en **todas** las pólizas por `numero_normalizado` (la
misma normalización de HU-014: sin mayúsculas, acentos ni espacios repetidos). `crear_poliza` la usa
antes de escribir y responde `409 numero_duplicado` en `numero` con «Ya existe la póliza Nº X
(aseguradora, cliente)». Como la renovación emite por `crear_poliza`, queda cubierta igual.

`GET /api/polizas/validar-numero?num=` ya no necesita la aseguradora (se acepta y se ignora por
compatibilidad) y devuelve, además de `disponible` y `mensaje`, la póliza existente
(`{id, numero, aseguradora, cliente}`) para que el asistente enlace a ella.

**No** se vuelve global la `UniqueConstraint(aseguradora, numero_normalizado)`:

- La importación del sistema anterior agrupa por (aseguradora, número), es idempotente y conserva
  la historia tal como viene; si el origen trajera el mismo número en dos aseguradoras, una
  restricción global haría fallar la corrida entera en vez de reportarlo. Hoy la base real no
  tiene números repetidos entre aseguradoras, pero la importación se vuelve a correr.
- La regla de AMER es de operación (no duplicar el trabajo al emitir); el servicio es el único
  camino de alta desde la aplicación (emisión y renovación), así que la validación basta.
- Si AMER confirma que nunca habrá dos aseguradoras con el mismo número, volverla global es una
  migración pequeña (pregunta abierta).

La carrera de dos emisiones simultáneas con el mismo número en aseguradoras distintas no está
cubierta por la base; se acepta por el volumen de la agencia.

Renovación (HU-016): la renovación ya pedía capturar el número nuevo que asigna la aseguradora y
la restricción por aseguradora impedía reutilizar el de la póliza anterior, así que la regla es
coherente: **una renovación con el mismo número de la anterior se rechaza**. Si AMER renueva
pólizas que conservan su número, deberá registrarse como anexo de vigencia o con un sufijo
(pregunta abierta).

En el asistente, el número se consulta 400 ms después de la última tecla (debounce) y otra vez al
presionar «Siguiente sección»; mientras exista, el paso 1 no avanza. El enlace lleva a
`/polizas/<id>?tab=archivos`, donde se suben los documentos.

## D3 — Alta rápida de cliente en un diálogo propio

`ClienteRapidoDialogo` (en `pages/polizas`) reutiliza lo del módulo de clientes sin tocar
`ClienteFormPage`: `clienteVacio`, `validarCliente`, `crearCliente`, `validarDocumento`,
`posiblesDuplicados` y `hayDatosParaDuplicados` de `api/clientes.ts`, y `erroresPorCampo`.
Campos: tipo (Persona, Empresa, Consorcio), tipo y número de documento, nombres y apellidos o
razón social, teléfono, correo y ciudad. Los mínimos los decide el backend (los mismos de HU-009);
el cliente nace Prospecto y se convierte en Cliente al emitir la póliza (regla de HU-012).

El aviso de duplicados se consulta al salir de nombre, documento, teléfono y correo, como en el
alta; cada posible duplicado activo trae «Usar este cliente», que lo elige como tomador y cierra
el diálogo. El botón «Crear cliente» aparece bajo el buscador cuando no hay cliente elegido y el
usuario tiene `clientes.crear`. Lo escrito en el buscador se propone como documento (si son
dígitos) o como nombres.

## D4 — Observaciones: campo de la póliza, edición por un endpoint propio

`Poliza.observaciones` es `TextField(blank=True)` (máximo 2000 caracteres validado en el esquema
de entrada). Se captura en el paso 2, debajo del riesgo (no en el paso 4, para no tocar el bloque
del vendedor), se muestra en el resumen y se guarda al emitir; el borrador lo conserva porque
guarda el formulario completo. La renovación no la hereda (es una observación de esa vigencia).

`PATCH /api/polizas/{id}/observaciones` con `polizas.editar` y `services.exigir_edicion` (el
Asesor, sólo las suyas). Sin cambio real no escribe nada; con cambio, deja en la bitácora una
edición «Editó las observaciones» con `cambios: {observaciones: {antes, despues}}`, que el
historial de HU-030 ya presenta como «Edición» con el antes y el después. El detalle la muestra
en una tarjeta «Observaciones» de la pestaña Resumen con «Editar» para quien puede editar.

## Migración

`0014_poliza_observaciones_y_contrato`: agrega `Poliza.observaciones` y actualiza los `choices` de
`ArchivoPoliza.tipo_documento`. Sin migración de datos.
