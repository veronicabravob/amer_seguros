## Context

- HU-008 creó `apps/clientes` con el modelo `Cliente` (tipo, documento, nombres o razón social,
  contacto, ciudad, estado), la unicidad `(tipo_documento, documento_normalizado)`, el listado
  (`services._base()`) y las tuplas de roles de `apps/clientes/permisos.py`.
- La bitácora genérica (`apps.core.models.Bitacora`, `registrar_evento`) ya existe: el alta
  deja un evento `crear` sobre `clientes.Cliente`, que HU-010 mostrará en la actividad.
- Las pólizas no existen aún (E4/E5): la transición automática Prospecto → Cliente (RN-2) y el
  envío de notificaciones (RN-3, HU-026) quedan como puntos de extensión.

## Goals / Non-Goals

**Goals**
- Alta de persona, empresa y consorcio con los mínimos de cada tipo y validación del documento.
- Borradores que no aparecen en el listado ni en los selectores y que se pueden retomar.
- Autorización de tratamiento de datos con fecha y usuario.

**Non-Goals**
- Edición y cambio de estado del cliente (HU-011); ficha (HU-010).
- Envío de notificaciones (HU-026); catálogo de ciudades o departamentos (texto libre).
- Representante legal del consorcio o la empresa.

## Decisions

### D1 — Campos nuevos de `Cliente`

| Campo | Tipo | Regla |
|---|---|---|
| `fecha_nacimiento` | `DateField` nulo | sólo persona |
| `genero` | choices `Femenino`, `Masculino`, `Otro` | sólo persona, opcional |
| `estado_civil` | choices `Soltero(a)`, `Casado(a)`, `Unión libre`, `Divorciado(a)`, `Viudo(a)` | sólo persona, opcional |
| `pais` | `CharField(60)` | `Colombia` por defecto |
| `departamento` | `CharField(60)` | texto libre |
| `categoria` | choices `VIP`, `Corporativo`, `Referido` | opcional |
| `referido_por` | `CharField(120)` | opcional |
| `ingreso_mensual`, `patrimonio` | `DecimalField(14, 2)` nulo, `MinValueValidator(0)` | RN-4 |
| `casa_propia`, `tiene_hijos`, `vehiculo_propio` | `BooleanField` | |
| `observaciones` | `TextField` | |
| `autoriza_datos` | `BooleanField` | CA-5 |
| `autoriza_datos_en`, `autoriza_datos_por` | `DateTimeField` / FK `Usuario` nulos | los fija el servicio |
| `notif_poliza_por_vencer`, `notif_cobros_por_vencer` | `BooleanField` (sí) | preferencias |
| `notif_soat_por_vencer`, `notif_cumpleanos`, `notif_aviso_cancelacion` | `BooleanField` (no) | preferencias |
| `es_borrador` | `BooleanField` indexado | CA-6 |

Para Empresa y Consorcio el servicio limpia los campos de persona natural (nombres, apellidos,
fecha de nacimiento, género, estado civil, hijos): la pantalla los oculta, no sólo los deshabilita.

### D2 — Documento (`apps/clientes/documentos.py`)

`normalizar_documento(tipo_documento, texto)` devuelve la forma guardada o lanza
`ValidationError`:

| Tipo | Acepta | Guarda |
|---|---|---|
| C.C. | 5 a 10 dígitos, con o sin puntos | `79.512.334` |
| C.E. | 3 a 15 letras o dígitos | en mayúsculas, sin espacios ni puntos |
| NIT | `apps.catalogos.nit.normalizar_nit` (con DV) | `800.451.223-2` |
| Pasaporte | 5 a 20 letras o dígitos | en mayúsculas |

Tipos de documento por tipo de cliente: Persona → C.C., C.E., NIT, Pasaporte; Empresa y
Consorcio → sólo NIT (si no se envía, se asume NIT). La unicidad (RN-1) se comprueba en el
servicio contra `(tipo_documento, documento_normalizado)` —también contra los borradores, que
comparten la restricción de la base— y responde `409 documento_duplicado` en el campo
`documento`.

`GET /api/clientes/validar-documento?tipo_documento=&doc=&excluir=` responde
`{disponible, documento, mensaje}` sin lanzar error (formato inválido → `disponible=false` con el
mensaje). La pantalla lo consulta al salir del campo (decisión abierta 4): el error aparece antes
de guardar, y el `POST` vuelve a validar.

### D3 — Mínimos por tipo (decisión abierta 2)

| Tipo | Obligatorios |
|---|---|
| Persona | tipo de documento, documento, nombres, apellidos, teléfono |
| Empresa / Consorcio | NIT, razón social, teléfono |

Faltantes → `422` con `campo` = el primero y `detalle` con todos (`{"campo": ["Este campo es
obligatorio"]}`). El correo es opcional, pero si viene debe tener formato válido (CA-4); la
pantalla lo comprueba antes de enviar y el modelo (`EmailField`) lo vuelve a validar.

### D4 — Estado inicial y RN-2 (decisión abierta 3)

El alta ignora cualquier `estado` recibido: todo cliente nace `Prospecto`. La transición a
`Cliente` vive en un único lugar, `services.marcar_cliente_por_poliza_vigente(usuario, cliente)`,
que pasa un Prospecto a Cliente y deja un evento `cambiar_estado` en la bitácora (no hace nada
si ya es Cliente o está Inactivo). La emisión de pólizas (HU-014) la llamará al dejar una
póliza vigente; mientras tanto la cubren las pruebas unitarias.

### D5 — Autorización de datos (CA-5, RN-3)

Al pasar `autoriza_datos` de falso a verdadero, el servicio fija `autoriza_datos_en = now()` y
`autoriza_datos_por = usuario`; al desactivarla, los limpia. Las preferencias de notificación se
guardan siempre (decisión abierta 3 de HU-010): `services.puede_notificar(cliente, preferencia)`
es `autoriza_datos and preferencia` y es lo que consultará el envío (HU-026). La pantalla avisa
"Sin autorización no se enviarán correos automáticos" cuando la marca está apagada.

### D6 — Borradores (CA-6, decisión abierta 1)

Un borrador es un `Cliente` con `es_borrador=True` (no una tabla aparte): comparte validaciones
de formato (correo, números no negativos, documento si viene) pero no exige los mínimos.
`services._base()` excluye los borradores, así que no aparecen en el listado, sus contadores, ni
en `clientes_seleccionables()`.

| Método | Ruta | Qué hace |
|---|---|---|
| POST | `/api/clientes` (`borrador: true`) | guarda un borrador nuevo |
| GET | `/api/clientes/borradores` | borradores pendientes (más recientes primero) |
| GET | `/api/clientes/borradores/{id}` | un borrador para retomarlo |
| PUT | `/api/clientes/borradores/{id}` | lo actualiza; con `borrador: false` lo completa (valida los mínimos y lo vuelve un Prospecto) |
| DELETE | `/api/clientes/borradores/{id}` | lo descarta |

Los borradores son de la agencia (cualquiera con rol de edición los retoma). El listado muestra
el botón "Borradores (N)" sólo cuando hay alguno.

### D7 — Permisos y bitácora

Crear, validar documento y operar borradores: `ROLES_EDICION` (Administrador, Asesor,
Recepción) con `requiere_rol`. El alta registra `crear` con `resumen="Creó el cliente …"`; el
borrador, `crear` con `datos={"borrador": true}`; completar el borrador, `crear` con
`resumen="Registró el cliente …"`.

### D8 — Frontend

- `app/src/api/clientes.ts`: `ClienteEntrada`, `clienteVacio(tipo)`, `validarCliente` (mínimos,
  correo y números), `crearCliente`, `validarDocumento`, `listarBorradores`, `obtenerBorrador`,
  `actualizarBorrador`, `descartarBorrador`, `TIPOS_DOCUMENTO_POR_TIPO`.
- `ClienteFormPage.tsx`: `?tipo=` (alta) o `?borrador=<id>` (retomar). Los campos de persona
  sólo se montan para Persona. "Crear cliente" valida y, si el API acepta, lleva a
  `/clientes?estado=Prospecto` (el nuevo queda primero, CA-2). "Guardar borrador" lleva a
  `/clientes`. "Cancelar" y "Volver" piden confirmación con `Modal` si hay cambios (CA-7).

`data-testid`: `tipo-cliente-{persona|empresa|consorcio}`, `campo-<campo>`, `error-<campo>`,
`btn-crear-cliente-form`, `btn-guardar-borrador`, `btn-cancelar-cliente`,
`modal-descartar`, `btn-seguir-editando`, `btn-descartar-cambios`, `autoriza-datos`,
`autoriza-datos-info`, `btn-borradores`, `borrador-fila`.

## Risks / Trade-offs

- **Borradores con documento**: comparten la restricción única con los clientes; un borrador con
  un documento ya usado se rechaza igual que un alta. Es intencional: evita sorpresas al
  completarlo.
- **Ciudad y departamento en texto libre** hasta que exista un catálogo; el listado ya agrupa
  por la ciudad normalizada.
