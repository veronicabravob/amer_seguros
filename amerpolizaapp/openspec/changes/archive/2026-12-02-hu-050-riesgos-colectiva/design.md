# Diseño — HU-050 riesgos de la póliza colectiva

## D1 — Modelo `RiesgoPoliza`

Pertenece a una póliza (`related_name="riesgos"`, `CASCADE`, como el resto del expediente) y hereda
de `ModeloAuditable`. Campos: `fecha_ingreso`, `placa` (`max_length=10`, vacía fuera de los ramos de
vehículos), `nombre_asegurado` (160), `numero_identificacion` (20), `prima_neta`
(`DecimalField(14, 2)`), `estado` (`Activo` / `Retirado`), `fecha_retiro`, `observacion_retiro`
(500), `retirado_por` y `retirado_en`. Restricción única `(poliza, placa)` condicionada a
`estado = Activo` y placa no vacía: una placa retirada puede volver a ingresar. Ordenado por `id`
(el orden en que se registraron).

No se borra (RN-7): retirar es un cambio de estado. `ArchivoPoliza` gana `riesgo` (FK opcional,
`SET_NULL`) para la tarjeta de propiedad de cada placa (D6). `Poliza.TipoColectivo` gana
`EMPRESARIAL`. Todo en la migración `0019_riesgos_de_poliza_colectiva` (sólo agrega).

## D2 — ¿Ramo de vehículos?

`RamoPrincipal.riesgos_con_placa`: la línea exige `tarjeta_propiedad` (HU-032) **o** su nombre
normalizado (sin acentos, minúsculas) contiene `auto`, `vehicul` o `moto`. La doble condición
evita depender sólo de la configuración de documentos, que el administrador puede vaciar. Se expone
en `RamoOut.riesgos_con_placa` para que el asistente sepa si pide placa sin repetir la regla, y en
la respuesta del listado de riesgos (`con_placa`).

## D3 — Validación (`apps/polizas/riesgos.py`)

- `normalizar_placa`: mayúsculas y sin nada que no sea letra o número (`abc-12 3` → `ABC123`).
  Válida con 5 a 8 caracteres.
- `validar(lista, inicio, fin, con_placa)` devuelve los riesgos limpios o lanza
  `ValidationError` con claves `riesgos[i].<campo>`: fecha de ingreso obligatoria y dentro de la
  vigencia (`inicio ≤ fecha ≤ fin`), placa obligatoria y válida en vehículos (vacía en los demás),
  sin repetir en la lista, nombre e identificación obligatorios (la identificación sólo letras,
  números, puntos y guiones), prima > 0. El manejador de `config.api` responde `422` con el
  primer campo y el detalle de todos.
- Los textos de entrada se limitan en el esquema (`RiesgoIn`), y `limites_frontend` los publica
  en `LIMITES.riesgo` (HU-048).

## D4 — Emisión

`emision.crear_poliza` llama a `riesgos.preparar_emision(datos)` antes de revisar obligatorios:

- Sólo en Colectiva; en otro tipo los riesgos se ignoran.
- Ramo de vehículos sin riesgos → `422` en `riesgos` («Agrega al menos un riesgo (vehículo)…») y
  no se reporta además el número de asegurados.
- Con riesgos: valida (D3), y **sobrescribe** `prima_neta` con la suma y `numero_asegurados` con la
  cantidad. Nunca se usa el total que envía la pantalla (CA-4).
- Tras `registrar_alta`, `riesgos.crear_en_emision` crea los riesgos en la misma transacción
  (`adjuntos.atomico`) y deja un evento «Registró N riesgos» con tipo `riesgo`.
- HU-032: `documentos.requeridos(..., tipo)` omite la tarjeta de propiedad en la Colectiva
  (se carga por riesgo). Los pendientes del detalle no cambian (RN-5): la tarjeta queda pendiente
  hasta que algún riesgo la tenga, porque la de un riesgo es un archivo de la póliza de ese tipo.

## D5 — Después de emitir

- `listar(usuario, poliza_id, estado, q)`: `estado` `activos` (por omisión), `retirados` o
  `todos`; `q` busca sin acentos ni mayúsculas en placa, nombre e identificación. Devuelve
  `con_placa`, los conteos por chip (con la búsqueda aplicada) y la prima total de los activos.
- `agregar`: póliza Colectiva (`409 no_colectiva`) y Vigente (`409 poliza_no_vigente`),
  `exigir_edicion` (Asesor, sólo las suyas), misma validación de D3 y placa única entre los
  activos de la póliza (`422` en `placa`). Bloquea la fila de la póliza (`select_for_update`).
- `retirar`: riesgo Activo (`409 riesgo_retirado`), póliza Vigente, fecha de retiro obligatoria,
  no anterior al ingreso y dentro de la vigencia, observación opcional (hasta 500).
- Agregar y retirar actualizan `numero_asegurados` a la cantidad de activos (RN-4) pero **no** la
  prima: la pestaña sugiere registrar un anexo (CA-9, pregunta abierta 1), porque los anexos los
  rehace otra HU para que su prima sea un valor adicional.
- Eventos de bitácora con `datos.tipo = "riesgo"`; el historial los muestra como «Riesgo».

## D6 — Tarjeta de propiedad por riesgo

`POST /api/riesgos/{id}/tarjeta` reutiliza `apps.core.adjuntos` (validación por contenido, 70 MB,
nombre interno aleatorio, `MEDIA_ROOT`) y crea un `ArchivoPoliza` de la póliza con
`tipo_documento = tarjeta_propiedad` y `riesgo` enlazado: aparece en la pestaña Archivos, se
descarga y se elimina por las rutas de HU-028. El riesgo muestra la más reciente no eliminada.

## D7 — Excel

`GET /api/polizas/{id}/riesgos/exportar` arma el archivo con `apps.exportaciones.archivos.a_xlsx`
(encabezado fijo, fechas y dinero con formato, textos neutralizados contra fórmulas): placa,
asegurado, identificación, fecha de ingreso, fecha de retiro, estado, prima neta y «Tiene tarjeta»
(Sí/No). Mismos filtros que la pestaña. Nombre `riesgos-<número de póliza>.xlsx`. Sin riesgos se
descarga igual, con el encabezado.

## D8 — Renovación

`renovacion.propuesta` agrega `datos.riesgos`: los activos con `fecha_ingreso` = inicio de la
nueva vigencia. El asistente los precarga en el paso 2 y viajan con la renovación; la emisión
(D4) los crea y, por cada placa que tenía tarjeta en la póliza anterior, copia la más reciente al
riesgo nuevo (`adjuntos.copiar`).

## D9 — Interfaz

- Paso 1: «Empresarial» en el tipo de colectivo. «Número de asegurados» queda en sólo lectura con
  la cantidad de riesgos cuando el ramo es de vehículos o ya hay riesgos («Se calcula con los
  riesgos del paso 2»); en los demás casos se sigue escribiendo. El texto de la pestaña
  «Asegurados» se reemplaza.
- Paso 2: componente `RiesgosColectiva` (tabla `.tbl` con `inp` por celda, botón «Agregar riesgo»,
  quitar con `actbtn` y `aria-label`, pie con «N riesgos · Total $»). Fecha de ingreso por omisión
  el inicio de la vigencia. Los errores del backend `riesgos[i].<campo>` llevan al paso 2.
- Paso 3: con riesgos, «Prima neta» en sólo lectura con la suma y la ayuda «Suma de N riesgos».
- Paso 4: fila «Riesgos» en el resumen.
- Detalle: pestaña «Riesgos» sólo en las colectivas (`RiesgosTab`), con `Chips`, buscador, tabla,
  diálogos `Modal` para agregar y retirar, carga de la tarjeta por fila y «Descargar riesgos».
  Tras agregar o retirar, `aviso-wn` con «Registrar anexo», que abre la pestaña Anexos con su
  diálogo.
