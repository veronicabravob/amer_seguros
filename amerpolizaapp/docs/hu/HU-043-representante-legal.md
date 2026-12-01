# HU-043 — Representante legal de la empresa

|  |  |
|---|---|
| **Épica** | E11 — Ajustes pedidos por AMER (30-nov) |
| **Prioridad** | Should |
| **Depende de** | HU-009 (alta), HU-010 (ficha), HU-011 (edición y bitácora), HU-040 (unificación) |
| **Tipo** | Datos nuevos del cliente + pantallas de alta, edición y ficha |

## Historia

**Como** asesor de la agencia
**quiero** registrar el representante legal de un cliente empresa (nombre, cédula y fecha de nacimiento)
**para** tener a mano a quien firma por la empresa sin buscarlo en las observaciones o en papeles.

Pedido textual de AMER: «En la opción de crear empresa, validar si se puede dejar la información
del representante legal: nombre, cédula, fecha de nacimiento».

## Criterios de aceptación

### CA-1 — Registrar el representante al crear la empresa
**CUANDO** el asesor crea un cliente Empresa o Consorcio y llena la sección «Representante legal»
(nombre completo, tipo de documento —C.C. por omisión, C.E. o pasaporte—, número y fecha de nacimiento)
**ENTONCES** el cliente se crea con esos datos y la ficha los muestra en el bloque «Representante
legal» (documento con su tipo y con puntos, fecha y edad).

### CA-2 — Todo opcional
**CUANDO** la sección se deja vacía
**ENTONCES** el cliente se crea igual y la ficha dice «Sin representante legal registrado».

### CA-3 — Sólo para empresa y consorcio
**CUANDO** el cliente es Persona
**ENTONCES** el alta y la edición no muestran la sección y, si la entrada trae datos de representante,
no se guardan.

### CA-4 — Validaciones
**CUANDO** la cédula del representante no tiene entre 5 y 10 dígitos (o la C.E. o el pasaporte no
cumplen su formato), la fecha de nacimiento es futura o el representante es menor de 18 años, o se
escribió su documento o su fecha sin su nombre
**ENTONCES** no se guarda y el mensaje aparece junto al campo. Un borrador guarda sin el nombre pero
no con un formato o una fecha inválidos.

### CA-5 — Edición y bitácora
**CUANDO** el asesor cambia los datos del representante desde «Editar»
**ENTONCES** la ficha muestra lo nuevo y la actividad del cliente registra el cambio con el valor
anterior y el nuevo («Representante legal: Laura → Mario»).

### CA-6 — Búsqueda
**CUANDO** se busca en el listado de clientes la cédula del representante (con o sin puntos)
**ENTONCES** aparece la empresa que representa. El nombre del representante no se busca.

## Decisiones (ver `design.md` del cambio)

- **Empresa y Consorcio**: el consorcio también actúa por un representante designado; ambos son
  personas jurídicas con razón social y NIT.
- **Columnas en `Cliente`** (migración `clientes/0004_representante_legal`), no un modelo aparte:
  un solo representante, sin historia propia más allá de la bitácora.
- **Documento**: mismas reglas de formato que el documento de una persona, sin NIT; **no es único**
  (una persona puede representar a varias empresas) y no se cruza con los clientes registrados.
- **Mayor de edad (18 años)** y fecha no futura. A la persona natural no se le exige edad (puede
  ser tomador un menor representado); esta HU no lo cambia.
- **Empresa → persona**: el tipo de cliente no se edita (HU-011), así que no ocurre en la
  aplicación. Por si llegara a permitirse, el servicio vacía el representante de toda Persona en
  cada guardado y el cambio quedaría en la bitácora. Al unificar (HU-040) una persona no recibe el
  representante de un absorbido: queda en sus observaciones.
- **Búsqueda**: sólo por el documento del representante, en el listado de clientes y en la
  búsqueda superior estando en Clientes. La búsqueda de pólizas no cambia.
- **Importación**: el Excel del sistema anterior no trae columnas del representante. «Nombre de
  contacto» sigue yendo a las observaciones (un contacto no es necesariamente el representante) y
  los archivos «cedula_representante…» ya se clasifican como cédula. No hay nada que importar.
- **Exportación**: el Excel de clientes (HU-025) no incluye aún el representante (ver preguntas).

## Preguntas abiertas para AMER

1. ¿El representante legal debe poder ser un cliente persona ya registrado (enlazado a su ficha),
   o basta con los datos escritos? Hoy son datos escritos.
2. ¿Necesitan más datos del representante (cargo, correo, teléfono, fecha de expedición de la
   cédula) o un representante suplente?
3. ¿Quieren notificar el cumpleaños del representante legal como el de las personas (HU-026)?
4. ¿El representante debe salir en el Excel de clientes y en algún documento de la póliza?
5. ¿Algún perfil de la agencia debería poder buscar por el **nombre** del representante?

## Notas de implementación

- Backend: `api/apps/clientes/{models,schemas,services,unificacion}.py`; reglas en
  `services.errores_representante` y `services.cumple_anios`.
- Frontend: `app/src/api/clientes.ts` (`validarCliente`, `edadEn`, `ETIQUETA_CAMPO`),
  `ClienteFormPage.tsx` (sección) y `ClienteDetailPage.tsx` (bloque).
- Pruebas: `api/apps/clientes/tests/test_representante.py`,
  `app/src/pages/clientes/ClienteRepresentante.test.tsx` y
  `e2e/specs/hu-043-representante-legal.spec.ts`.
