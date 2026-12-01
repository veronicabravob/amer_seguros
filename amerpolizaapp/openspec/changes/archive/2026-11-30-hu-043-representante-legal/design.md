# Diseño — HU-043 representante legal de la empresa

## Context

`Cliente` (`apps/clientes/models.py`) tiene `tipo` Persona, Empresa o Consorcio. Para Empresa y
Consorcio guarda `razon_social` y NIT; los campos de persona natural (`CAMPOS_PERSONA`) se vacían
en el servicio (`_VACIOS_PERSONA`). La edición (HU-011) audita cada campo de `CAMPOS_EDITABLES`
con su `verbose_name`. El tipo de cliente no se edita (HU-011 D4): se elige al empezar el alta.

## Goals / Non-Goals

**Goals**
- Nombre, tipo y número de documento y fecha de nacimiento del representante legal de Empresa y
  Consorcio, opcionales, con las validaciones del documento de persona.
- Alta, borrador, edición, ficha, bitácora y búsqueda por el documento del representante.

**Non-Goals**
- Enlazar el representante con un cliente persona registrado (ver preguntas abiertas de la HU).
- Varios representantes, suplentes, cargo, correo o teléfono del representante.
- Importación, exportación y asistente de pólizas: no cambian.

## Decisions

### D1 — Columnas en `Cliente`, no un modelo aparte

| Campo | Tipo | Regla |
|---|---|---|
| `representante_nombre` | texto 160 | espacios colapsados |
| `representante_tipo_documento` | choices `C.C.`, `C.E.`, `Pasaporte` | vacío si no hay número; `C.C.` por omisión |
| `representante_documento` | texto 20 | formato de `normalizar_documento` (C.C. con puntos) |
| `representante_documento_normalizado` | texto 20, no editable, índice | dígitos y letras, para buscar |
| `representante_fecha_nacimiento` | fecha nula | no futura, mayor de edad |

Un solo representante por cliente y sin historia propia (la bitácora guarda los cambios): un
modelo aparte agregaría una relación, un formulario anidado y otra consulta a la ficha sin que
AMER lo haya pedido. Migración `0004_representante_legal` sólo agrega columnas (vacías en los
clientes existentes): no hay datos que migrar.

Aplica a Empresa **y Consorcio**: el consorcio también actúa por medio de un representante
designado en el documento de constitución, y ambos comparten las reglas de persona jurídica
(razón social, NIT). `Cliente.CAMPOS_REPRESENTANTE` lista los campos.

### D2 — Validaciones

- Tipo de documento: C.C., C.E. o Pasaporte (el representante es una persona natural: NIT no).
  Si no hay número se guarda vacío; si hay número y no tipo, C.C.
- Número: `normalizar_documento` del cliente (C.C. 5 a 10 dígitos sin cero inicial y con puntos;
  C.E. 3 a 15; pasaporte 5 a 20), mensaje en `representante_documento`. **No es único**: una
  persona puede representar a varias empresas, y no se cruza con el documento de los clientes.
- Fecha de nacimiento: no futura («La fecha de nacimiento no puede ser futura») y de alguien con
  18 años cumplidos hoy («El representante legal debe ser mayor de edad»). En Colombia la mayoría
  de edad es a los 18 y un menor no puede ser representante legal de una sociedad. A la persona
  natural no se le exige edad (puede ser tomador un menor representado); esta HU no cambia eso.
- Nombre: obligatorio si hay documento o fecha, al crear, completar un borrador o editar; un
  borrador guarda lo que haya (como con los mínimos del cliente, HU-009 CA-6). Los errores de
  formato y de fecha sí se validan en el borrador, como el documento del cliente.
- Se validan en el backend (`validar_representante`, 422 con el campo) y, para responder sin ir al
  servidor, la fecha y el nombre también en `validarCliente` del frontend.

### D3 — Persona y cambio de tipo

El tipo no cambia después del alta, así que «una empresa que pasa a persona» no ocurre en la
aplicación. Aun así, igual que con los campos de persona, `_aplicar_datos` **vacía** el
representante de todo cliente Persona en cada guardado: si en el futuro se permitiera cambiar el
tipo, el representante se borraría y el cambio quedaría en la bitácora (antes → vacío). Al
unificar clientes (HU-040) un cliente Persona no recibe el representante de un absorbido; el
nombre y el documento del representante del absorbido que no quepan quedan en las observaciones.

### D4 — Búsqueda

`_buscar_texto` agrega la columna `representante_documento_normalizado` a las de documento: buscar
`79512334` o `79.512.334` encuentra la empresa. No se busca por el **nombre** del representante:
un nombre común («Carlos») traería empresas que no se buscaban. La búsqueda de pólizas no cambia.

### D5 — Bitácora

Los cinco campos editables entran en `CAMPOS_EDITABLES`: la edición los compara y los registra con
su `verbose_name` («nombre del representante legal»…), y la ficha los muestra con
`ETIQUETA_CAMPO`. La fecha se guarda como texto ISO, como la de persona.

### D6 — Pantallas

- Formulario: `Seccion` «Representante legal» (icono de persona con insignia) tras «Datos
  principales», sólo si el tipo no es Persona; campos con `data-testid="campo-representante_*"`.
  La fecha lleva `max` = hoy. Reutiliza `texto()`, `CampoForm` y las clases `fgrid`/`field`.
- Ficha: tarjeta `card` con `sc-hd` «Representante legal» e `info-grid` (nombre, documento con su
  tipo, fecha de nacimiento y edad); sin datos muestra «Sin representante legal registrado».

### D7 — Importación

El Excel del sistema anterior no trae columnas del representante. «Nombre de contacto» se sigue
guardando en las observaciones: un contacto no es necesariamente el representante legal. Los
archivos «cedula_representante…» ya se clasifican como cédula (HU-039). Nada que cambiar.

## Risks / Trade-offs

- Columnas en `Cliente` hacen más ancha la tabla; son cinco y opcionales.
- La mayoría de edad se calcula con la fecha de hoy al guardar: un representante registrado con
  17 años y 364 días no se acepta hasta el día siguiente. Es lo esperado.
