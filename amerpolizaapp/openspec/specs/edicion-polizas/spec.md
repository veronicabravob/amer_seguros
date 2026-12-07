# edicion-polizas Specification

## Purpose
Permite corregir una póliza ya emitida (vendedor, partes, número, fechas, valores…) con las mismas
reglas de la emisión, sin perder pagos ni descuadrar anexos, cuotas, giros o comisiones, y dejando
cada cambio en el historial.

## Requirements

### Requirement: Editar una póliza emitida
Quien tiene `polizas.editar` sobre una póliza (según su alcance) SHALL poder abrir «Editar» desde el
detalle y ver los valores actuales: número, tomador, asegurado y relación, aseguradora, ramo, campos
del tipo, fechas de inicio, fin y expedición, renovable, riesgo, beneficiario oneroso, periodicidad,
prima neta inicial (sin anexos), valor asegurado, gastos, % IVA, % comisión (sólo con
`comisiones.ver`), vendedor y observaciones. Al guardar, el sistema SHALL aplicar sólo los campos
cambiados y el detalle SHALL mostrar los datos nuevos. El tipo de póliza no SHALL cambiarse.

#### Scenario: Corregir el vendedor
- **WHEN** el Administrador edita una póliza y cambia el vendedor por otro vendedor activo
- **THEN** la póliza queda con el vendedor nuevo, su sede y su cuenta dueña, y la comisión del vendedor se calcula con el esquema del vendedor nuevo

#### Scenario: Corregir el número
- **WHEN** se cambia el número de la póliza por uno libre en su aseguradora
- **THEN** la póliza queda con el número nuevo

### Requirement: Validaciones de la emisión al editar
La edición SHALL aplicar las validaciones de la emisión: obligatorios por tipo, cliente activo,
aseguradora y ramo activos y asociados (si cambian), vendedor que el usuario puede asignar (si
cambia), fin posterior al inicio, fecha de expedición obligatoria (puede ser posterior al inicio,
HU-051) y prima mayor que cero, con 422 en el campo y sin cambiar nada. Un
número que ya usa otra póliza de la misma aseguradora SHALL responder 409 `numero_duplicado`.

#### Scenario: Número de otra póliza de la misma aseguradora
- **WHEN** se edita el número con uno que ya tiene otra póliza de la misma aseguradora
- **THEN** el sistema responde 409 `numero_duplicado` y la póliza no cambia

#### Scenario: Vendedor que el usuario no puede asignar
- **WHEN** un usuario edita el vendedor con uno inactivo o que no puede asignar
- **THEN** el sistema responde 422 en `vendedor_id` y la póliza no cambia

#### Scenario: Expedición vacía o posterior al inicio
- **WHEN** se edita la fecha de expedición dejándola vacía, y luego con una fecha posterior al inicio
- **THEN** el primer intento responde 422 en `fecha_expedicion` y el segundo se guarda

#### Scenario: Prima en cero
- **WHEN** se edita la prima neta con cero
- **THEN** el sistema responde 422 en `prima_neta`

### Requirement: Re-liquidación con anexos y cuotas
Si cambian la prima neta, los gastos, el % IVA, el % comisión, el valor asegurado, la aseguradora o
el ramo, el sistema SHALL re-liquidar en el servidor la prima inicial (con los porcentajes congelados
si no cambian la aseguradora ni el ramo), sumarle los valores de los anexos registrados, recalcular
la comisión del vendedor con sus porcentajes congelados y repartir el nuevo total en las cuotas sin
abonos. Las cuotas con abonos, los pagos, los recibos y los giros no SHALL modificarse. Si cambian
la vigencia o la periodicidad, el plan de cuotas SHALL regenerarse con la misma regla.

#### Scenario: Prima corregida en una póliza con anexo
- **WHEN** una póliza con prima inicial de 1.000.000 y un anexo de 200.000 se edita con prima inicial 1.500.000
- **THEN** la prima neta total de la póliza es 1.700.000 y el detalle muestra prima inicial 1.500.000 y anexos 200.000

#### Scenario: Prima corregida con una cuota pagada
- **WHEN** una póliza Mensual con la primera cuota pagada se edita con una prima mayor
- **THEN** la cuota pagada conserva su valor y su pago y la suma de las cuotas es el nuevo total a pagar

### Requirement: Bloqueos de la edición
El sistema SHALL responder 409 sin cambiar nada cuando: la póliza está Cancelada y se cambian
valores, fechas, periodicidad, aseguradora o ramo (`poliza_cancelada`); la póliza está Renovada y se
cambian sus fechas (`poliza_renovada`); se cambia la aseguradora y ya hay giros o comisiones cobradas
a la aseguradora sobre la póliza (`aseguradora_con_movimientos`); la vigencia nueva deja por fuera
el inicio de un anexo (`fechas_fuera_de_anexos`) o el ingreso o retiro de un riesgo
(`fechas_fuera_de_riesgos`). La pantalla de edición SHALL mostrar esos bloqueos y deshabilitar los
campos correspondientes.

#### Scenario: Póliza cancelada
- **WHEN** se intenta cambiar la prima de una póliza cancelada
- **THEN** el sistema responde 409 `poliza_cancelada`, pero sí permite corregir su vendedor

#### Scenario: Aseguradora con giros
- **WHEN** se intenta cambiar la aseguradora de una póliza cuyo pago ya se giró a la aseguradora
- **THEN** el sistema responde 409 `aseguradora_con_movimientos`

#### Scenario: Vigencia que deja un anexo por fuera
- **WHEN** se acorta la vigencia de modo que un anexo queda antes del inicio o después del fin
- **THEN** el sistema responde 409 `fechas_fuera_de_anexos`

### Requirement: Rastro de la edición
Cada edición con cambios SHALL quedar en el historial y la actividad de la póliza como «Edición»,
con quién, cuándo y cada campo cambiado con su valor anterior y el nuevo. Una edición sin cambios
reales no SHALL escribir nada.

#### Scenario: Historial de la corrección del vendedor
- **WHEN** se cambia el vendedor y la prima de una póliza
- **THEN** el historial muestra una entrada «Edición» con «Vendedor: anterior → nuevo» y «Prima neta: anterior → nueva»

### Requirement: Permiso para editar
Editar SHALL exigir `polizas.editar` sobre esa póliza según el alcance del perfil: sin el permiso, o
con alcance «propias» sobre una póliza ajena, el detalle no SHALL mostrar «Editar» y el API SHALL
responder 403 (auditado).

#### Scenario: Sin permiso
- **WHEN** un Asesor comercial (sin `polizas.editar` desde HU-049) intenta editar una póliza por el API
- **THEN** el sistema responde 403, la póliza no cambia y su detalle no muestra «Editar»

#### Scenario: El Técnico edita una póliza de otra cuenta
- **WHEN** un usuario Técnico (alcance «todas») edita el riesgo de una póliza de otra cuenta
- **THEN** la póliza queda con el riesgo nuevo

#### Scenario: Póliza ajena con alcance propias
- **WHEN** un usuario que sólo puede editar sus pólizas intenta editar una póliza de otra cuenta
- **THEN** el sistema responde 403
