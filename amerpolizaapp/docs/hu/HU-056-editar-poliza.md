# HU-056 — Editar una póliza emitida

|  |  |
|---|---|
| **Épica** | E12 — Ajustes pedidos por AMER (06-dic) |
| **Prioridad** | Must (error reportado en producción) |
| **Depende de** | HU-013 (detalle), HU-014 (emisión), HU-015 (liquidación), HU-017/HU-018 (vendedor y su comisión congelada), HU-020 (permisos), HU-030 (historial), HU-033 (cuotas), HU-035/HU-036 (giros y comisiones por cobrar), HU-044 (número único por aseguradora), HU-045 (cancelación), HU-050 (riesgos), HU-054 (anexos con prima adicional) |
| **Tipo** | Acción nueva sobre la póliza |

## Historia

**Como** usuaria que registra pólizas
**quiero** corregir los datos de una póliza ya emitida (vendedor, prima, fechas, cliente…)
**para** no tener que dejarla mal ni volver a crearla cuando me equivoco al emitirla.

## Pedido textual (06-dic)

«editar la póliza tampoco deja, o sea si le queda a uno algo mal no lo deja; es que me confundí de
vendedor y no me deja editarlo.» «Dar opción de editar las pólizas si algo queda mal.»

## Contexto

El detalle de la póliza mostraba el botón «Editar» a quien tiene `polizas.editar` sobre esa póliza,
pero el botón no hacía nada: la única edición posible después de emitir eran las observaciones
(HU-044) y la periodicidad (HU-033). La póliza guarda la liquidación congelada (HU-015 RN-3), la
comisión congelada del vendedor (HU-018), la cuenta dueña que decide «sus pólizas» (HU-020) y, desde
HU-054, el total vigente = prima inicial + anexos; de esos campos dependen las cuotas, la cartera,
los giros y las comisiones por cobrar.

## Criterios de aceptación

### CA-1 — Editar
**CUANDO** quien puede editar la póliza (`polizas.editar` con su alcance) usa «Editar» en el detalle
**ENTONCES** se abre la pantalla «Editar póliza» con los valores actuales: número, tomador,
asegurado y relación, aseguradora, ramo, campos del tipo (colectivo, asegurados, agrupación),
fechas de inicio, fin y expedición, renovable, riesgo, beneficiario oneroso (si la línea lo
admite), periodicidad, prima neta **inicial**, valor asegurado, gastos, % IVA, % comisión (sólo con
`comisiones.ver`), vendedor y observaciones. Al guardar, la póliza queda con los datos nuevos y el
detalle los muestra.

### CA-2 — Mismas validaciones que la emisión
**CUANDO** falta un obligatorio, el cliente, la aseguradora, el ramo o el vendedor no son válidos,
las fechas no cuadran o la prima no es positiva
**ENTONCES** el API responde 422 en el campo (los mismos mensajes de la emisión) y nada cambia.
Un número que ya existe en la misma aseguradora responde 409 `numero_duplicado` (HU-044).

### CA-3 — Vendedor (el caso reportado)
**CUANDO** se cambia el vendedor
**ENTONCES** sólo se ofrecen los vendedores que el usuario puede asignar (como al emitir, HU-017 y
HU-041); la sede y la cuenta dueña siguen al vendedor nuevo; la comisión del vendedor se vuelve a
congelar con el esquema del vendedor nuevo sobre los valores de la póliza.

### CA-4 — Dinero
**CUANDO** cambian la prima, los porcentajes, los gastos, el valor asegurado, la aseguradora o el
ramo
**ENTONCES** el backend re-liquida la prima **inicial** (nunca confía en totales del cliente), le
suma los anexos ya registrados (total = inicial editada + anexos), vuelve a calcular la comisión del
vendedor con su % congelado y reparte el nuevo total en las cuotas sin abonos; los pagos aplicados
no se tocan y, si lo pagado supera el total nuevo, queda como saldo a favor.

### CA-5 — Fechas
**CUANDO** cambian la vigencia o la periodicidad
**ENTONCES** se regenera el plan de cuotas sin tocar las cuotas con abonos. Si un anexo o un riesgo
quedaría fuera de la vigencia nueva, el API responde 409 con un mensaje claro y nada cambia.

### CA-6 — Bloqueos
**CUANDO** la póliza está Cancelada
**ENTONCES** sólo se corrigen sus datos (número, partes, vendedor, riesgo, observaciones…): cambiar
valores, fechas, periodicidad, aseguradora o ramo responde 409 `poliza_cancelada`.
**CUANDO** la póliza está Renovada
**ENTONCES** sus fechas no cambian (409 `poliza_renovada`): la renovación empieza donde termina ésta.
**CUANDO** ya hay giros a la aseguradora o comisiones cobradas a la aseguradora sobre las cuotas de
la póliza
**ENTONCES** la aseguradora no se puede cambiar (409 `aseguradora_con_movimientos`).
La pantalla muestra estos bloqueos antes de guardar y deshabilita esos campos.

### CA-7 — Historial
**CUANDO** se guarda una edición con cambios
**ENTONCES** el historial (y la actividad) de la póliza muestra «Edición» con quién, cuándo y cada
campo cambiado «antes → después». Sin cambios reales no se escribe nada.

### CA-8 — Permisos
**CUANDO** el usuario no tiene `polizas.editar`, o lo tiene sólo sobre sus pólizas y ésta no es suya
**ENTONCES** no ve «Editar» y el API responde 403 (auditado). Con la matriz de HU-049 editan el
Administrador, Cobros y el Técnico (todas las pólizas); el Asesor comercial no edita.

## Reglas de negocio

- RN-1 — El permiso es `polizas.editar` con su alcance (HU-020/HU-049); no se crea uno nuevo.
- RN-2 — El tipo de póliza (Individual, Colectiva, Agrupadora) no se cambia al editar: cambia sus
  campos obligatorios y, en la Colectiva, sus riesgos.
- RN-3 — La prima que se edita es la **inicial** (la de la emisión); los anexos conservan sus
  valores y se suman (HU-054 D1).
- RN-4 — La comisión del vendedor sigue al vendedor nuevo. Hoy la aplicación no registra
  liquidaciones ni pagos a vendedores (HU-037 está pendiente): la consulta por periodo (HU-018) lee
  lo congelado en la póliza. Cuando exista HU-037, cambiar el vendedor de una póliza ya liquidada
  deberá bloquearse.
- RN-5 — Pagos, recibos, giros y comisiones cobradas nunca se modifican al editar.

## Datos y API

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/polizas/{id}/edicion` | Valores editables (prima inicial), opciones (aseguradoras, ramos, vendedores asignables), anexos y bloqueos; 403 sin edición |
| PATCH | `/api/polizas/{id}` | Sólo los campos enviados → 200 con el detalle; 422 por campo; 409 `numero_duplicado`, `poliza_cancelada`, `poliza_renovada`, `aseguradora_con_movimientos`, `fechas_fuera_de_anexos`, `fechas_fuera_de_riesgos`; 403 sin `polizas.editar` sobre la póliza |

Sin migraciones.

## Notas de diseño

Ver `openspec/changes/archive/2026-12-07-hu-056-editar-poliza/design.md`. La edición es un PATCH
atómico con la fila bloqueada; reutiliza los validadores de la emisión, la liquidación de HU-015
y `cuotas.sincronizar`; escribe un evento `editar` con `cambios` que el historial ya sabe mostrar.

## Preguntas abiertas para AMER

1. ¿Qué campos quieren bloquear cuando la póliza ya tiene pagos (p. ej. la prima o la aseguradora
   una vez el cliente pagó)? Hoy se permite y lo pagado se conserva.
2. ¿La edición debe pedir un motivo u observación obligatoria? Hoy queda quién, cuándo y qué cambió.
3. ¿Cambiar el tomador debe pedir también corregir los recibos de caja ya emitidos a nombre del
   anterior? Hoy los recibos se conservan como se emitieron.
4. Cuando exista la liquidación de vendedores (HU-037), ¿se bloquea el cambio de vendedor de una
   póliza ya liquidada o se registra un ajuste?

## Hecho cuando

- [x] Unitarias y API: edición, validaciones, unicidad, permisos (403 y alcance), vendedor, dinero
  con anexos y cuotas pagadas, fechas, bloqueos e historial (`apps/polizas/tests/test_edicion.py`).
- [x] Vitest: pantalla «Editar póliza» (`PolizaEditPage.test.tsx`).
- [x] E2E `e2e/specs/hu-056-editar-poliza.spec.ts`.
