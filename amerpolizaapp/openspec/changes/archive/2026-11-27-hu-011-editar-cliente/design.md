## Context

- HU-009 dejó las reglas del alta en `services` (`_aplicar_datos`,
  `validar_documento_y_minimos`, `CAMPOS_EDITABLES`) y el formulario `ClienteFormPage.tsx`.
- HU-010 dejó la ficha, la actividad leída de la bitácora y el formato de auditoría
  `datos={"cambios": {campo: {"antes", "despues"}}}`.
- No existen pólizas (E4/E5): los conteos de pólizas emitidas y vigentes son puntos de
  extensión.

## Goals / Non-Goals

**Goals**
- Editar los datos del cliente con las reglas del alta y auditoría campo a campo.
- Ciclo de estado con transiciones explícitas y bloqueo por pólizas vigentes.

**Non-Goals**
- Eliminar o fusionar clientes. Corrección administrativa del documento (proceso externo).
- Cambiar el tipo de cliente (Persona/Empresa/Consorcio): requiere un alta nueva.

## Decisions

### D1 — Edición (`PUT /api/clientes/{id}`)

Recibe `ClienteDatosIn` completo (el mismo cuerpo del alta, sin `tipo` ni `estado`) y reutiliza
`_aplicar_datos` y `validar_documento_y_minimos(exigir_minimos=True)`: mismos mínimos, formato y
unicidad del documento (excluyendo al propio cliente), correo y números no negativos. La
autorización de datos conserva su fecha y usuario si sigue activa. Roles: `ROLES_EDICION`.

**CA-2**: si cambia `(tipo_documento, documento_normalizado)` y
`contar_polizas_emitidas(cliente) > 0`, responde `409 documento_con_polizas` en el campo
`documento`: "No se puede cambiar el documento: el cliente tiene N pólizas emitidas. Solicita
una corrección administrativa." La pantalla, que conoce el conteo por la ficha, deshabilita el
campo y lo explica.

### D2 — Estado (`PATCH /api/clientes/{id}/estado`)

`TRANSICIONES = {Prospecto: (Cliente,), Cliente: (Inactivo,), Inactivo: (Cliente,)}` (RN-1).
Cualquier otra, incluida la que deja el mismo estado, responde `409 transicion_no_permitida`.
**Prospecto → Inactivo se rechaza** (decisión abierta 2): RN-1 no la contempla; si negocio la
necesita, se agrega a la HU y a esta tabla. Inactivar con `contar_polizas_vigentes(cliente) > 0`
responde `409 cliente_con_polizas_vigentes` con el número ("tiene 2 pólizas vigentes"). La
vigencia la definirá HU-012 RN-1 dentro de ese único punto (decisión abierta 3). Roles:
`ROLES_CAMBIO_ESTADO` (Administrador, Asesor comercial).

Un cliente Inactivo sigue en el listado (filtro Inactivos) y en su ficha, pero sale de
`clientes_seleccionables()` (CA-3).

### D3 — Auditoría (RN-2, CA-5; decisión abierta 1)

Se reutiliza la bitácora genérica de `apps.core` (la misma que HU-020/024/030): `editar` con
`resumen="Editó correo, teléfono"` y `cambio de estado` con `resumen="Cambió el estado de
Cliente a Inactivo"`, ambos con `datos={"cambios": {campo: {"antes", "despues"}}}`. Fechas y
decimales se guardan como texto. Una edición sin cambios reales no escribe nada. El autor es el
usuario de la sesión y la fecha la estampa la bitácora; `actualizado_por` del cliente también se
actualiza.

### D4 — Pantalla

- Ruta nueva `/clientes/:id/editar` → `ClienteFormPage` en modo edición: carga la ficha,
  título "Editar cliente", botón "Guardar cambios" (`btn-guardar-cliente`), sin "Guardar
  borrador"; al guardar vuelve a la ficha. Cancelar con cambios pide confirmación (igual que
  HU-009). Con pólizas emitidas el documento se deshabilita con el aviso
  `documento-bloqueado`.
- Ficha: "Editar" (`btn-editar-cliente`, `ROLES_EDICION`) y el botón de estado
  (`btn-cambiar-estado`, `ROLES_CAMBIO_ESTADO`) con el texto según el estado actual ("Marcar
  como cliente", "Inactivar", "Reactivar"). Confirma con `Modal` (`modal-estado`,
  `btn-confirmar-estado`); un 409 se muestra dentro del modal (`estado-error`).

## Risks / Trade-offs

- **CA-2 y CA-4 sin pólizas reales**: los bloqueos se prueban en pytest sustituyendo los puntos
  de extensión y, en E2E, la respuesta 409 de CA-4 se intercepta para verificar el mensaje en
  pantalla. Cuando E4/E5 implementen los conteos, las pruebas E2E pasan a datos sembrados.
- **PUT completo**: el formulario envía todos los campos; un cliente de API que omita campos los
  deja en su valor por defecto. Es el contrato de `PUT`.
