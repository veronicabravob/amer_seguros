# HU-048 — Validación de campos y límites de entrada

|  |  |
|---|---|
| **Épica** | Transversal (calidad del API, la importación y los formularios) |
| **Prioridad** | Must |
| **Depende de** | `apps/core/services.guardar`, manejador de errores del API, importación del sistema anterior (HU-039, HU-040) |
| **Tipo** | Corrección: ningún dato fuera de rango debe terminar en un error interno (500) |

## Historia

**Como** persona de la agencia
**quiero** que un dato demasiado largo, un número enorme o una fecha absurda se rechace con un mensaje claro
**para** saber qué corregir en lugar de ver «Ocurrió un error inesperado», y para que una importación no se pierda entera por una celda mala.

## Contexto

Las pruebas corren en SQLite, que no aplica `max_length` ni `max_digits`; producción corre en
PostgreSQL, que sí. Un texto más largo que su columna lanzaba `DataError`, que el API respondía como
500. La mayoría de escrituras pasan por `guardar()` con `full_clean()` (bien), pero una auditoría
encontró los huecos que se listan abajo; cada uno se verificó en el código antes de cambiarlo.

## Criterios de aceptación

### CA-1 — Fuera de rango es 422, nunca 500
**CUANDO** la base rechaza un dato por largo, dígitos o rango, o un número se desborda
**ENTONCES** el API responde 422 `entrada_invalida` «Algún dato es demasiado largo o está fuera del rango permitido. Revisa los datos enviados»; el log guarda la ruta y el tipo de error, sin el valor.

### CA-2 — La cartera no se cae por una celda
**CUANDO** el listado «Por cobrar» trae un saldo de más de 14 dígitos, NaN o infinito, un «n/N» con N > 120, o una póliza cuya escritura falla
**ENTONCES** esa póliza queda en el reporte como error y sin cambios, y las demás se ajustan (también en la simulación).

### CA-3 — Procedencia con celdas largas
**CUANDO** el `IDENTIFICADOR`, el archivo o la hoja no caben en sus columnas (120, 255, 60)
**ENTONCES** se guarda el comienzo del identificador más una huella única y estable, y el archivo y la hoja recortados; una segunda corrida encuentra el mismo registro.

### CA-4 — Motivos de anexo importados
**CUANDO** el motivo de un anexo importado tiene más de 120 caracteres
**ENTONCES** se recorta a 120 y se crea con la misma validación que en pantalla.

### CA-5 — Columnas normalizadas
**CUANDO** un texto al máximo de su columna se alarga al normalizarse (`ß` → `ss`)
**ENTONCES** la columna de búsqueda se recorta a su ancho y el registro se guarda.

### CA-6 — Número de póliza importado
**CUANDO** el número tiene más de 40 caracteres, o es un repetido y el sufijo « (n)» no cabe
**ENTONCES** la fila se reporta («…supera los 40 caracteres…») y no se importa; no se recorta.

### CA-7 — Observaciones al unificar o importar clientes
**CUANDO** al unificar o importar las observaciones pasan de 2000 caracteres
**ENTONCES** se recortan con «… [recortado]» (el texto completo queda en la bitácora o en la procedencia) y el cliente se puede seguir editando.

### CA-8 — Esquemas no más laxos que el modelo
**CUANDO** se envía al API un texto más largo, un decimal con más dígitos, un entero fuera de rango o una opción que el modelo no admite
**ENTONCES** responde 422 del esquema con el campo en el detalle. Una prueba recorre los esquemas de entrada y los compara con su modelo.

### CA-9 — Fechas razonables
**CUANDO** una fecha de cliente, pago, recibo, giro, pago de comisiones o gestión de cobro tiene un año fuera de 1900–2100, o la fecha de nacimiento es futura
**ENTONCES** responde 422 con el campo y «La fecha debe estar entre los años 1900 y 2100» (o «La fecha no puede ser posterior a hoy»).

### CA-10 — Búsquedas, listas y borradores con tope
**CUANDO** `q` pasa de 100 caracteres, un giro o pago de comisiones elige más de 2000 cuotas, un ramo trae más de 100 comisiones o el borrador de póliza pasa de 64 KB
**ENTONCES** el API responde 422.

### CA-11 — Formularios con los mismos límites
**CUANDO** se escribe en los formularios de cliente, usuario, vendedor, aseguradora, ramo, sede, catálogos simples, motivos o el asistente de póliza, o en los buscadores
**ENTONCES** el campo no admite más caracteres de los que acepta el API y la fecha de nacimiento no admite una fecha futura. Los límites salen de `app/src/data/limites.ts`, que genera el backend.

## Hallazgos de la auditoría

| # | Hallazgo | Resultado |
|---|---|---|
| 1 | `DataError` sin manejador (500) | **Confirmado.** Manejador 422 para `DataError`, `OverflowError` e `InvalidOperation`. Reproducido en PostgreSQL. |
| 2 | Cartera: `dinero` sin tope, `quantize` fuera del `try`, N sin máximo, `ValidationError` de `_registrar_pago`, todo en un `atomic()` | **Confirmado** (`1e40` lanzaba `InvalidOperation`; NaN también al comparar). Cada póliza ya era un *savepoint*, pero la excepción subía y revertía todo: ahora se captura por póliza. |
| 3 | `RegistroImportado.identificador` (120) desde celdas crudas | **Confirmado.** Comienzo + huella SHA-1 en lugar de un recorte simple (un recorte podía juntar dos filas distintas bajo la restricción única). |
| 4 | `MotivoPoliza` con `objects.create(nombre=<celda>)` | **Confirmado.** Recorte a 120 y `guardar()` con validación. |
| 5 | Columnas normalizadas que se alargan | **Confirmado** (`ß`, `ﬁ`; `İ` en el correo). Se recortan; prueba genérica sobre `apps.get_models()`. |
| 6 | `Poliza.numero` + « (2)» | **Confirmado parcialmente:** `persistir` ya lo rechazaba con `clean_fields` (no era 500), pero con un mensaje técnico. Ahora se reporta con un mensaje claro, también el número de más de 40. |
| 7 | Observaciones fusionadas > 2000 | **Confirmado** (el esquema admite 2000 y el modelo no tenía límite). También en la importación de clientes. |
| 8 | Esquemas más laxos | **Confirmado** en `ClienteDatosIn.documento`, `VendedorIn`, `SedeIn`, `CatalogoIn`, `GestionIn`, `PagoIn`, porcentajes y `PolizaIn` (opciones y conteos sin tope). `AseguradoraIn.nit` 30 vs 13 **se descarta**: se acepta con espacios y se normaliza a 13 (excepción documentada en la prueba). |
| 9 | Fechas sin cota | **Confirmado.** Validadores de modelo y chequeo en los servicios. |
| 10 | `q` y listas sin tope | **Confirmado.** |
| 11 | Frontend sin `maxLength` | **Confirmado.** |

## Notas de diseño

- Ver `openspec/changes/archive/*-hu-048-validacion-campos/design.md` (D1–D7).
- Límites comunes en `api/apps/core/limites.py`; prueba esquema → modelo en
  `api/apps/core/tests/test_limites_esquemas.py`; pruebas de PostgreSQL en
  `api/apps/core/tests/test_hu048_postgres.py` (se saltan en SQLite).
- `python manage.py limites_frontend` regenera `app/src/data/limites.ts` (`--revisar` sólo compara).

## Dudas y decisiones para revisar

- **Contrato**: un canal, resultado, medio o «recibido por» fuera de las opciones en
  `POST /api/polizas/{id}/cobros|pagos` ahora es 422 del esquema (campo en `detalle`, `campo` nulo)
  en lugar del 422 del servicio con `campo`. Los formularios usan listas, así que no se nota; el
  vacío sigue dando el mensaje por campo. Los giros y pagos de comisiones conservan el mensaje del
  servicio.
- **Datos ya guardados**: un cliente con observaciones de más de 2000 o una fecha de nacimiento
  fuera de rango (de una importación anterior) no se puede guardar hasta corregirlas (antes ya
  pasaba con las observaciones por el esquema). No se recortaron con una migración de datos para no
  perder texto; conviene revisar la base de producción con una consulta.
- **Topes elegidos**: N ≤ 120 cuotas, 2000 cuotas por giro/pago de comisiones, 100 comisiones por
  ramo, 64 KB de borrador, conteos ≤ 1.000.000. Son holgados; ajustarlos es cambiar
  `apps/core/limites.py`.
- **Vigencia de la póliza** y `notificaciones/procesar` no se tocaron: están en HU-046.
- **Conflictos esperables al integrar**: los formularios (`ClienteFormPage`, `PolizaCreatePage`,
  `UsuarioFormPage`) y los listados sólo ganaron atributos (`maxLength`, `min`, `max`) y una
  importación, en commits propios al final. Las migraciones `clientes/0004`, `cobros/0004` y
  `polizas/0014` sólo agregan validadores: si otra rama usa esos números, renumerar.
