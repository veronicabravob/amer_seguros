## ADDED Requirements

### Requirement: Resumen de la póliza

El sistema DEBE (MUST) mostrar en `/polizas/{id}` el número, el estado de vigencia y la barra de
vigencia de la póliza, y en la pestaña Resumen: cliente, documento, tipo, aseguradora, ramo,
riesgo, fechas de expedición, inicio y fin, si es renovable, forma de pago y asesor asignado. El
detalle DEBE ser de sólo lectura. Cualquier usuario con `polizas.ver` DEBE poder consultarlo
dentro de su alcance (HU-012 D4).

#### Scenario: Apertura de /polizas/{id}

- **WHEN** el asesor abre `/polizas/{id}` de una póliza existente
- **THEN** ve cliente, documento, aseguradora, ramo, riesgo, fechas de expedición, inicio y fin, si es renovable, forma de pago y asesor asignado

### Requirement: Valores liquidados

La tarjeta lateral DEBE (MUST) mostrar prima anual, prima neta, gastos, IVA, comisión, valor
asegurado y total a pagar tal como se guardaron con la póliza, coherentes entre sí: prima neta más
el IVA de la prima es la prima anual, y el total a pagar es prima neta más gastos más IVA. La
comisión DEBE mostrarse sólo a quien tiene `comisiones.ver`; para los demás el API NO DEBE
entregarla y la fila NO DEBE aparecer.

#### Scenario: Tarjeta lateral coherente

- **WHEN** la administradora consulta la tarjeta lateral de una póliza
- **THEN** ve prima anual, prima neta, gastos, IVA, comisión, valor asegurado y total a pagar en pesos
- **AND** la prima neta más el IVA de la prima suma la prima anual y el total a pagar suma prima neta, gastos e IVA

#### Scenario: Sin permiso de comisiones

- **WHEN** un usuario de Cobros consulta el detalle de una póliza
- **THEN** la tarjeta lateral no muestra la fila de comisión
- **AND** el API entrega `pct_comision` y `valor_comision` en `null`

### Requirement: Tomador y asegurado

La pestaña "Tomador y asegurado" DEBE (MUST) mostrar nombre, documento y tipo de persona del
tomador y del asegurado, la relación entre ellos y los datos del beneficiario oneroso cuando el
ramo lo exige.

#### Scenario: Pestaña con ambos y su relación

- **WHEN** el asesor abre la pestaña "Tomador y asegurado" de una póliza con un asegurado distinto del tomador
- **THEN** ve nombre y documento de ambos y la relación entre ellos
- **AND** si el ramo exige beneficiario oneroso, ve su nombre, documento y si va en la remisión

### Requirement: Beneficiario oneroso no aplicable

Cuando el ramo de la póliza no exige beneficiario oneroso, el bloque DEBE (MUST) mostrar "No
aplica" en lugar de datos vacíos.

#### Scenario: Ramo que no lo exige

- **WHEN** el asesor abre "Tomador y asegurado" de una póliza de un ramo que no exige beneficiario oneroso
- **THEN** el bloque del beneficiario muestra "No aplica"

### Requirement: Navegación entre pestañas

Al cambiar de pestaña el contenido DEBE (MUST) cambiar sin recargar la página y la pestaña activa
DEBE quedar marcada. Las pestañas Anexos, Archivos y Siniestros DEBEN mostrar el número real de
registros, y la pestaña Actividad los eventos de la póliza.

#### Scenario: Cambio de pestaña sin recargar

- **WHEN** el asesor pasa de "Resumen" a "Tomador y asegurado" y luego a "Actividad"
- **THEN** el contenido cambia sin recargar la página y la pestaña activa queda marcada
- **AND** la actividad muestra el registro de la póliza

### Requirement: Retorno al listado

"Volver al listado" DEBE (MUST) regresar a `/polizas` conservando los filtros que el listado
tenía al abrir el detalle.

#### Scenario: Volver al listado conservando filtros

- **WHEN** el asesor abre una póliza desde el listado filtrado por "Por vencer" y presiona "Volver al listado"
- **THEN** regresa a `/polizas` con el chip "Por vencer" activo y el mismo resultado

### Requirement: Póliza inexistente

Al abrir un identificador que no existe, o que el usuario no puede ver, el sistema DEBE (MUST)
mostrar "Póliza no encontrada" con un enlace al listado, sin error técnico.

#### Scenario: Identificador que no existe

- **WHEN** el asesor abre `/polizas/{id}` con un id que no existe
- **THEN** ve "Póliza no encontrada" con enlace al listado

### Requirement: Edición limitada a las pólizas propias

Las acciones Editar y Renovar DEBEN (MUST) aparecer sólo cuando el usuario puede editar esa póliza:
el Administrador cualquiera, el Asesor comercial sólo aquellas donde figura como asesor asignado,
y Cobros y Recepción ninguna. El backend DEBE verificarlo con la matriz de permisos y el asesor
asignado.

#### Scenario: Asesor con una póliza propia y una ajena

- **WHEN** un asesor abre una póliza donde es el asesor asignado y otra de otro asesor de su sede
- **THEN** ve "Editar" y "Renovar" en la propia
- **AND** no los ve en la ajena
