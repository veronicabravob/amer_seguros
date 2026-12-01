# HU-044 — Emisión de póliza: contrato, número único, cliente nuevo y observaciones

|  |  |
|---|---|
| **Épica** | E11 — Ajustes pedidos por AMER (30-nov) |
| **Prioridad** | Must |
| **Depende de** | HU-014 (asistente), HU-016 (renovación), HU-028 y HU-032 (archivos y documentos), HU-009 y HU-040 (alta de clientes y duplicados), HU-030 (historial) |
| **Tipo** | Ajuste de la emisión |

## Historia

**Como** asesor de la agencia
**quiero** adjuntar el contrato, no poder repetir un número de póliza, crear el cliente sin salir del
asistente y dejar observaciones en la póliza
**para** no duplicar pólizas, trabajar sobre la que ya existe y emitir sin interrupciones.

## Pedidos textuales de AMER (30-nov)

- «En los documentos adicionales a crear póliza, un documento de opción CONTRATO».
- «Colocar comando si hay número de póliza ya creada con ese número no se deje crear una nueva. Esto
  para que las personas se vayan a la que ya está creada y suba los anexos sobre la misma póliza».
- «Cuando no está creado el cliente, cuando estamos creando la póliza si es posible crear el
  cliente desde ahí».
- «En la creación de pólizas en la información que se diligencia dejar un cuadro para
  observaciones».

## Criterios de aceptación

### CA-1 — Contrato como tipo de documento
**CUANDO** se carga un archivo en la pestaña Archivos de la póliza o en el paso 4 del asistente
**ENTONCES** se puede elegir el tipo «Contrato». En el asistente aparece como «Documento adicional»
opcional; si la línea (ramo principal) lo exige, se pide como obligatorio. La importación de
archivos deduce «Contrato» cuando el nombre contiene «contrato».

### CA-2 — Número único por aseguradora (ajustado con la respuesta de AMER)
**CUANDO** se escribe en el paso 1 un número de póliza que ya existe
**ENTONCES**
- si es de la **misma aseguradora** elegida, el asistente muestra «Ya existe la póliza Nº X
  (aseguradora, cliente)» con el enlace «Ir a la póliza para subir los anexos» (abre su pestaña
  Archivos) y no deja avanzar; el backend lo rechaza al emitir y al renovar (`409 numero_duplicado`);
- si es de **otra aseguradora**, sólo lo advierte («… en otra aseguradora: verifica que no sea la
  misma; puedes continuar») con el mismo enlace, y deja continuar;
- si **aún no hay aseguradora**, avisa sin bloquear y vuelve a validar al elegirla.

### CA-5 — Contrato en Cumplimiento y en la renovación (respuesta de AMER)
**CUANDO** se instala la versión
**ENTONCES** la línea Cumplimiento (si existe) queda exigiendo el Contrato, sin perder sus otros
documentos; se cambia después en Configuración › Ramos principales.
**CUANDO** se renueva una póliza que tiene contrato y no se carga uno nuevo
**ENTONCES** la renovación lleva una copia del contrato, que cuenta como entregado si la línea lo
exige.

### CA-3 — Crear el cliente desde el asistente
**CUANDO** el cliente no está registrado y el usuario tiene permiso de crear clientes
**ENTONCES** «Crear cliente» abre un diálogo con los datos mínimos (tipo, tipo y número de
documento, nombres y apellidos o razón social, teléfono, correo, ciudad) y el aviso de posibles
duplicados de HU-040 (con «Usar este cliente»); al guardar, queda elegido como tomador. Sin el
permiso, el botón no aparece.

### CA-4 — Observaciones
**CUANDO** se emite una póliza
**ENTONCES** el paso 2 tiene un campo «Observaciones» opcional (hasta 2000 caracteres) que se ve en
el resumen y queda en la póliza. El detalle las muestra y quien puede editar la póliza las cambia
después; cada cambio queda en el historial con el texto anterior y el nuevo.

## Reglas de negocio

- RN-1 — El número de póliza es único **por aseguradora**, sin distinguir mayúsculas, acentos ni
  espacios repetidos (como HU-014 RN-1). Entre aseguradoras distintas se puede repetir: sólo se
  advierte (respuesta de AMER, 30-nov).
- RN-2 — La renovación captura el número nuevo; en la misma aseguradora no puede reutilizar el de
  la póliza anterior.
- RN-3 — La renovación copia el contrato de la póliza anterior (salvo que se cargue otro), además de
  la tarjeta de propiedad y la cédula (HU-032). Las observaciones no se heredan.
- RN-4 — Al instalar, Cumplimiento exige el contrato (migración `catalogos/0010`, idempotente y
  reversible); las demás líneas no. Se configura en Configuración › Ramos principales. La semilla
  de demostración deja Cumplimiento sin documentos para las pruebas.

## Datos y API

| Método | Ruta | Cambio |
|---|---|---|
| GET | `/api/polizas/validar-numero?num=&aseguradora=` | `disponible = false` sólo en la misma aseguradora (`misma_aseguradora`); trae `poliza` `{id, numero, aseguradora, cliente}` si existe en cualquiera |
| POST | `/api/polizas` y `/con-documentos` | `observaciones`; `documento_contrato` en el multipart |
| POST | `/api/polizas/{id}/renovar/con-documentos` | `documento_contrato` |
| PATCH | `/api/polizas/{id}/observaciones` | Nuevo, con `polizas.editar` (el Asesor, sólo las suyas) |

Migraciones: `polizas/0014_poliza_observaciones_y_contrato` (campo `Poliza.observaciones` y tipo
`contrato` en `ArchivoPoliza.tipo_documento`) y `catalogos/0010_contrato_en_cumplimiento` (datos).

## Notas de diseño

Ver `openspec/changes/archive/*-hu-044-emision-mejoras/design.md` y, para los ajustes con las
respuestas de AMER, `openspec/changes/archive/*-hu-044-045-respuestas-amer/design.md`. Lo principal:

- **Número**: la regla de la aplicación coincide con la restricción de la base (aseguradora,
  número normalizado). El asistente consulta con la aseguradora elegida al cambiar el número o la
  aseguradora; sólo bloquea si es la misma.
- **D3 — Alta rápida**: diálogo propio (`ClienteRapidoDialogo`) que reutiliza las funciones de
  `api/clientes.ts`; no se tocó `ClienteFormPage` ni el modelo de clientes.
- **D4 — Observaciones**: en el paso 2 (no en el 4, para no mover el bloque del vendedor).

## Respuestas de AMER (30-nov)

1. ¿Mismo número en dos aseguradoras? **Sí puede pasar**; en la misma aseguradora es muy poco
   probable → bloquea en la misma, advierte en otra (CA-2, RN-1).
2. ¿Alguna línea exige el contrato? **Cumplimiento** → migración de datos (CA-5, RN-4).
3. ¿El contrato se copia a la renovación? **Sí**: las de cumplimiento casi no se renuevan, pero si
   pasa es el mismo contrato (CA-5, RN-3).

## Preguntas abiertas para AMER

1. Cuando una aseguradora renueva **conservando el número**, ¿cómo lo registran? En la misma
   aseguradora la renovación exige un número nuevo; las alternativas son registrarla como anexo o
   usar un sufijo (p. ej. «-2027»).
2. ¿Las observaciones deben verlas todos los perfiles (hoy sí) o sólo quien puede editar la póliza?

## Hecho cuando

- [x] Unitarias: contrato exigible y opcional, número único por aseguradora en emisión y
  renovación, contrato copiado en la renovación, migración de Cumplimiento,
  observaciones al emitir y al editar con historial y permisos (`test_emision_hu044.py`,
  `test_emision*.py`, `test_archivos.py`).
- [x] Vitest: asistente (aviso del número, alta rápida, observaciones, contrato) y detalle.
- [x] E2E `e2e/specs/hu-044-emision-mejoras.spec.ts`, un test por escenario; `hu-014` CA-5
  actualizado al mensaje nuevo.
