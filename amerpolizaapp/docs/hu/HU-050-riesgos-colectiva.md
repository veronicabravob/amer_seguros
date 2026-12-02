# HU-050 — Riesgos de la póliza colectiva

|  |  |
|---|---|
| **Épica** | E12 — Ajustes pedidos por AMER (02-dic) |
| **Prioridad** | Must |
| **Depende de** | HU-005 (ramos principales), HU-013 (detalle), HU-014 (asistente de emisión), HU-015 (liquidación), HU-016 (renovación), HU-020 (permisos), HU-025 (exportar), HU-027 (anexos), HU-028 (archivos), HU-030 (historial), HU-032 (documentos obligatorios), HU-048 (límites de entrada) |
| **Tipo** | Ampliación del asistente de emisión y pestaña nueva del expediente |

## Historia

**Como** asesora de la agencia
**quiero** registrar en una póliza colectiva cada riesgo que la compone (cada vehículo o cada
persona asegurada), con su prima, y poder retirarlos después
**para** saber a quién pertenece cada vehículo, que el valor de la póliza salga de la suma de sus
riesgos y poder entregarle al cliente el listado cuando lo pida.

## Pedido textual de AMER (02-dic)

«Creación de póliza colectiva (se utiliza para pólizas de autos y vida). Opción de tipo de
colectivo – anexar Empresarial. Paso dos: si es una póliza colectiva de autos se pueda agregar cada
vehículo que hace parte de la póliza colectiva. Ejemplo: Póliza maestra número 123, que se coloca
en el paso 1. Pero en este paso 2 se pueda tener una casilla de ingresar riesgos, que tenga para
cada uno: Fecha de ingreso – Placa – Nombre de asegurado – número de identificación – valor de
prima neta. (Estos datos porque a veces son pólizas que toma una empresa y ingresa los carros de
los empleados; entonces dejar de una vez a quién pertenece cada carro y si cancelan o retiran el
carro se tenga registro; también se puede hacer el movimiento de cancelar y se coloque fecha de
retiro. La idea es que estos riesgos si se necesitan descargar se pueda hacer, ejemplo para
informes para el cliente; si es posible que a cada riesgo que ingresen se le pueda cargar la
tarjeta de propiedad del vehículo, sería un botón de cargue de documento para cada placa.) Y que
al sumar los diferentes riesgos del paso 2, en el paso 3 traiga todo el valor de la póliza
colectiva.»

## Contexto

La póliza ya tenía el tipo Colectiva con «Tipo de colectivo» (Empleados, Deudores, Estudiantes,
Asociados) y «Número de asegurados», pero no guardaba quiénes eran: el paso 1 decía que los
asegurados se gestionaban «desde la pestaña Asegurados», una pestaña que no existía. La prima era
una sola cifra escrita a mano en el paso 3.

## Criterios de aceptación

### CA-1 — Tipo de colectivo Empresarial
**CUANDO** la asesora elige el tipo Colectiva
**ENTONCES** «Tipo de colectivo» ofrece también **Empresarial** (además de Empleados, Deudores,
Estudiantes y Asociados) y el backend lo acepta.

### CA-2 — Riesgos en el paso 2
**CUANDO** la póliza es Colectiva
**ENTONCES** el paso 2 muestra la tabla «Riesgos» para agregar, editar y quitar filas con fecha de
ingreso (por omisión el inicio de la vigencia), placa (sólo si el ramo es de vehículos), nombre del
asegurado, número de identificación y prima neta, con el conteo y el total que se van sumando.
Si el ramo es de vehículos hace falta al menos un riesgo; en los demás ramos (p. ej. Vida) los
riesgos son opcionales.

### CA-3 — Validaciones de cada riesgo
**CUANDO** un riesgo no tiene fecha de ingreso, nombre, identificación o prima (> 0), la fecha está
fuera de la vigencia, o la placa falta (ramo de vehículos), no es válida o se repite en la póliza
**ENTONCES** el asistente no avanza y señala la fila y el campo; el backend valida lo mismo al
emitir y responde 422 con la ruta del campo (p. ej. `riesgos[2].placa`).

### CA-4 — La prima es la suma de los riesgos
**CUANDO** la colectiva tiene riesgos
**ENTONCES** en el paso 3 la prima neta es la suma de sus primas (sólo lectura, con «N riesgos»), la
liquidación se calcula sobre esa suma y el backend la vuelve a sumar al emitir (no usa el total que
envía la pantalla). El número de asegurados es la cantidad de riesgos.

### CA-5 — Borrador
**CUANDO** la asesora deja el asistente a medias
**ENTONCES** el borrador guarda también los riesgos y al retomarlo vuelven tal cual.

### CA-6 — Pestaña «Riesgos» del detalle
**CUANDO** se abre una póliza colectiva
**ENTONCES** el detalle tiene la pestaña «Riesgos» con su contador (riesgos activos), los chips
Activos / Retirados / Todos con su conteo, la búsqueda por placa, nombre o identificación, el total
de prima de los activos y, por riesgo, su estado, fechas, prima y tarjeta de propiedad.

### CA-7 — Agregar un riesgo después de emitir
**CUANDO** quien puede editar la póliza usa «Agregar riesgo» en una póliza Vigente
**ENTONCES** registra fecha de ingreso (dentro de la vigencia), placa (vehículos), nombre,
identificación y prima; queda Activo y en el historial y la actividad de la póliza.

### CA-8 — Retirar un riesgo
**CUANDO** quien puede editar la póliza usa «Retirar» en un riesgo activo
**ENTONCES** indica la fecha de retiro (no anterior al ingreso, dentro de la vigencia) y una
observación opcional; el riesgo queda Retirado con quién y cuándo, sigue en el listado (chip
«Retirados») y el retiro queda en el historial. Su placa puede volver a ingresar después.

### CA-9 — El valor de la póliza no cambia solo
**CUANDO** se agrega o se retira un riesgo después de emitir
**ENTONCES** la prima de la póliza no se recalcula: la pestaña avisa «Si este movimiento cambia el
valor de la póliza, registra un anexo» con el botón «Registrar anexo».

### CA-10 — Tarjeta de propiedad por placa
**CUANDO** quien puede editar la póliza carga la tarjeta de propiedad de un riesgo
**ENTONCES** el archivo se valida y guarda como cualquier archivo de la póliza (HU-028: PDF, JPG,
PNG, DOCX o XLSX de hasta 70 MB), queda con el tipo «Tarjeta de propiedad» y la placa, aparece
también en la pestaña Archivos y el riesgo muestra el enlace para descargarla.

### CA-11 — Descargar los riesgos
**CUANDO** se usa «Descargar riesgos»
**ENTONCES** se descarga un Excel con placa, asegurado, identificación, fecha de ingreso, fecha de
retiro, estado, prima neta y si tiene tarjeta, con el filtro de la pestaña (activos, retirados o
todos, y la búsqueda).

### CA-12 — Renovación
**CUANDO** se renueva una póliza colectiva con riesgos
**ENTONCES** el asistente de renovación trae sus riesgos **activos** con fecha de ingreso = inicio
de la nueva vigencia (editables), y al renovar las tarjetas de propiedad de esas placas se copian
a los riesgos nuevos.

## Reglas de negocio

- RN-1 — **Ramo de vehículos**: su ramo principal exige la tarjeta de propiedad (HU-032) **o** su
  nombre contiene «auto», «vehícul» o «moto» (sin distinguir mayúsculas ni acentos). Sólo en ellos
  se pide la placa y es obligatorio al menos un riesgo. Lo calcula el backend y lo entrega con el
  ramo (`riesgos_con_placa`).
- RN-2 — **Placa** normalizada: mayúsculas, sin espacios ni guiones (`abc-12 3` → `ABC123`), sólo
  letras y números, de 5 a 8 caracteres. Única entre los riesgos **activos** de la misma póliza.
- RN-3 — Límites (HU-048): nombre del asegurado 160, identificación 20, observación del retiro
  500, hasta 500 riesgos por emisión; el borrador admite hasta 256 KB. La identificación admite
  letras, números, puntos y guiones.
- RN-4 — Con riesgos, prima neta = suma de las primas de los riesgos y número de asegurados =
  cantidad de riesgos, siempre calculados en el backend al emitir. Después de emitir, el número de
  asegurados sigue a los riesgos activos; la prima no (CA-9).
- RN-5 — En la colectiva la tarjeta de propiedad se carga por riesgo: la emisión no la exige a
  nivel de póliza (sí la póliza y la cédula que exija la línea). Mientras ningún riesgo tenga
  tarjeta, la póliza la sigue mostrando como documento pendiente.
- RN-6 — Permisos: ver con `polizas.ver`; agregar, retirar y cargar la tarjeta con
  `polizas.editar` sobre esa póliza (el Asesor, sólo las suyas). Sólo en pólizas Vigentes (no
  canceladas ni renovadas); la tarjeta se puede cargar en cualquier estado.
- RN-7 — Un riesgo no se borra: se retira. Agregar, retirar y cargar la tarjeta quedan en el
  historial («Riesgo») y en la actividad.

## Datos y API

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/api/polizas`, `/con-documentos`, `/{id}/renovar…` | `riesgos: [{fecha_ingreso, placa, nombre_asegurado, numero_identificacion, prima_neta}]` (sólo Colectiva); 422 en `riesgos` o `riesgos[i].<campo>` |
| GET | `/api/polizas/{id}/riesgos?estado=activos\|retirados\|todos&q=` | `{con_placa, resultados, conteos, total_prima_activos}` |
| POST | `/api/polizas/{id}/riesgos` | Agregar un riesgo → 201; 409 `no_colectiva` / `poliza_no_vigente`; 422 por campo |
| POST | `/api/riesgos/{id}/retirar` | `{fecha_retiro, observacion}` → 200; 409 `riesgo_retirado` / `poliza_no_vigente`; 422 por campo |
| POST | `/api/riesgos/{id}/tarjeta` | Multipart `archivo` → 201 con el archivo (tipo `tarjeta_propiedad`) |
| GET | `/api/polizas/{id}/riesgos/exportar?estado=&q=` | El Excel de CA-11 |
| GET | `/api/polizas/{id}/renovacion` | `datos.riesgos`: los activos con la fecha de ingreso de la renovación |
| GET | `/api/ramos` | `riesgos_con_placa` (RN-1) |
| GET | `/api/polizas/{id}` | `contadores.riesgos` (activos) |

Migración: `polizas/0019_riesgos_de_poliza_colectiva` (Empresarial en `tipo_colectivo`, modelo
`RiesgoPoliza`, `ArchivoPoliza.riesgo`).

## Notas de diseño

Ver `openspec/changes/archive/2026-12-02-hu-050-riesgos-colectiva/design.md`. El asistente valida
los riesgos en pantalla como ayuda; la regla la aplica el backend antes de escribir nada, en la
misma transacción de la emisión. La tarjeta de cada riesgo es un `ArchivoPoliza` con el riesgo
enlazado: comparte validación, almacenamiento, descarga y eliminación lógica con HU-028.

## Preguntas abiertas para AMER

1. ¿Agregar o retirar un riesgo después de emitir debe generar automáticamente un anexo (cobro
   adicional) o una devolución a prorrata? Hoy no cambia el valor de la póliza: se avisa que se
   registre un anexo.
2. En Vida colectiva no hay placa: ¿qué datos se piden por asegurado (fecha de nacimiento,
   parentesco, valor asegurado individual, beneficiarios)? Hoy: fecha de ingreso, nombre,
   identificación y prima.
3. ¿Los riesgos deben aparecer en la exportación de producción (una fila por riesgo) o basta con
   la descarga de la pestaña?
4. ¿Se debe poder corregir un riesgo mal digitado después de emitir (hoy se retira y se agrega de
   nuevo), y quién puede hacerlo?
5. ¿El número de asegurados de una colectiva sin riesgos (Vida) debe seguir escribiéndose a mano?

## Hecho cuando

- [x] Unitarias: normalización y validación de riesgos, regla de vehículos, suma en la emisión,
  borrador, agregar/retirar/tarjeta, permisos, Excel y renovación
  (`apps/polizas/tests/test_riesgos.py`).
- [x] Vitest: tabla de riesgos del asistente, validación por paso y pestaña «Riesgos».
- [x] E2E `e2e/specs/hu-050-riesgos-colectiva.spec.ts`, un test por escenario.
