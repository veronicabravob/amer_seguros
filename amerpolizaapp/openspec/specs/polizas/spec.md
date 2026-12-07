# polizas Specification

## Purpose
Define cómo se consultan las pólizas de la agencia: el listado con su estado de vigencia calculado
contra la fecha del sistema, los filtros y las vistas, el detalle de cada póliza y el alcance de lo
que ve cada perfil: todas las pólizas de todas las sedes.

## Requirements

### Requirement: Listado con estado de vigencia

El sistema DEBE (MUST) mostrar en `/polizas` las pólizas visibles para el usuario, cada una con
número, riesgo, cliente y documento, aseguradora, ramo, prima anual, fechas de vigencia, la barra
de avance de la vigencia, el texto de días y el estado. El estado de vigencia DEBE calcularse
contra la fecha del sistema en la hora de Colombia, sin almacenarse: Vencida si la fecha fin es
anterior a hoy, Por vencer si vence dentro de los próximos 30 días (hoy incluido) y Vigente en
otro caso. El avance DEBE ser el porcentaje de días transcurridos entre inicio y fin, acotado a
0–100. El listado DEBE paginarse de a 25 registros.

#### Scenario: Apertura de /polizas con barra y días

- **WHEN** el asesor abre `/polizas`
- **THEN** cada fila muestra el estado (Vigente, Por vencer o Vencida), la barra de avance de la vigencia y el texto de días ("Vence en 12 días", "Vencida hace 26 días", "245 días restantes")

#### Scenario: Cálculo de estado, avance y días en los bordes

- **WHEN** el sistema calcula la vigencia de una póliza que vence hoy, de una vencida hace un día, de una que abarca un 29 de febrero y de una de un solo día
- **THEN** la que vence hoy está "Por vencer" con el texto "Vence hoy", la vencida hace un día dice "Vencida hace 1 día", el año bisiesto cuenta 366 días y el avance nunca sale de 0–100

### Requirement: Filtro por estado

Los chips Todas, Vigentes, Por vencer, Vencidas, Nuevas y Canceladas DEBEN (MUST) mostrar su
contador y filtrar el listado. «Canceladas» deja sólo las pólizas con estado Cancelada. El
encabezado DEBE indicar cuántas pólizas se muestran de cuántas hay, y el conteo DEBE corresponder al
total filtrado, no a la página.

#### Scenario: Chip "Por vencer"

- **WHEN** el asesor selecciona el chip "Por vencer"
- **THEN** la tabla muestra sólo pólizas cuyo vencimiento ocurre dentro de los próximos 30 días
- **AND** el encabezado indica cuántas de cuántas se muestran

#### Scenario: Chip "Canceladas"

- **WHEN** el asesor selecciona el chip "Canceladas"
- **THEN** la tabla muestra sólo pólizas canceladas, cada una con el estado «Cancelada», y el chip muestra cuántas hay

### Requirement: Filtro por aseguradora y ramo

Los selectores de aseguradora y de ramo DEBEN (MUST) ofrecer las aseguradoras y ramos de las
pólizas visibles y combinarse con el chip de estado activo y con la búsqueda.

#### Scenario: Ambos selectores con chip activo

- **WHEN** el asesor elige una aseguradora y un ramo con un chip de estado activo
- **THEN** el listado aplica los tres criterios a la vez

### Requirement: Cambio de vista

El listado DEBE (MUST) poder presentarse como tabla o como tarjetas sin perder filtros ni
búsqueda. Cada tarjeta DEBE mostrar número, cliente, aseguradora, ramo, prima y fecha de
vencimiento.

#### Scenario: Paso a tarjetas conservando filtros

- **WHEN** el asesor presiona "Tarjetas" con un filtro activo
- **THEN** los mismos resultados se presentan como tarjetas con número, cliente, aseguradora, ramo, prima y fecha de vencimiento
- **AND** el filtro sigue aplicado

### Requirement: Marcas de póliza nueva y renovada

Una póliza que proviene de una renovación DEBE (MUST) mostrar la etiqueta RENOV; una que no es
renovación y fue expedida en los últimos 30 días DEBE mostrar la etiqueta NUEVA. El chip "Nuevas"
DEBE usar la misma definición.

#### Scenario: Etiquetas NUEVA y RENOV

- **WHEN** el listado incluye una póliza nueva y una renovada
- **THEN** la fila de la nueva muestra NUEVA y la de la renovada muestra RENOV

### Requirement: Apertura del detalle

Al hacer clic en una fila o en una tarjeta el sistema DEBE (MUST) navegar a `/polizas/{id}`. La
casilla de selección NO DEBE navegar.

#### Scenario: Clic en la fila y en la casilla

- **WHEN** el asesor hace clic en la casilla de selección de una fila
- **THEN** la fila queda seleccionada y la ruta no cambia
- **AND WHEN** hace clic en la fila
- **THEN** navega a `/polizas/{id}`

### Requirement: Resultado vacío

Cuando la combinación de filtros no arroje resultados, el sistema DEBE (MUST) mostrar un estado
vacío con la acción "Limpiar filtros", que restablece el chip y los selectores.

#### Scenario: Combinación de filtros sin resultados

- **WHEN** la combinación de chip, aseguradora y ramo no arroja pólizas
- **THEN** se muestra el estado vacío con la acción "Limpiar filtros"
- **AND** al usarla vuelve a verse el listado completo

### Requirement: Alcance del listado: todas las sedes para todo perfil

Por decisión del producto (2026-11-27), todo usuario con `polizas.ver`, sea cual sea su perfil,
DEBE (MUST) ver en el listado, sus conteos, el detalle y las pólizas de la ficha del cliente las
pólizas de **todas las sedes**. La sede no restringe la consulta; lo que cada perfil puede editar
lo sigue decidiendo HU-020 (el asesor edita sólo las suyas). El API DEBE rechazar sin sesión con
`401`.

#### Scenario: Administrador y asesor de una sede

- **WHEN** la administradora y un asesor de la sede Tunja consultan `GET /api/polizas`
- **THEN** ambos reciben las pólizas de todas las sedes, también las de Duitama
- **AND** el total de la agencia es el mismo para los dos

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
entregarla y la fila NO DEBE aparecer. A quien tiene `comisiones.ver` la tarjeta DEBE mostrarle
además las retenciones de la aseguradora y la comisión neta guardadas (HU-015); para los demás el
API NO DEBE entregar retenciones ni comisión neta.

#### Scenario: Tarjeta lateral coherente

- **WHEN** la administradora consulta la tarjeta lateral de una póliza
- **THEN** ve prima anual, prima neta, gastos, IVA, comisión, retenciones, comisión neta, valor asegurado y total a pagar en pesos
- **AND** la prima neta más el IVA de la prima suma la prima anual y el total a pagar suma prima neta, gastos e IVA

#### Scenario: Sin permiso de comisiones

- **WHEN** un usuario de Cobros consulta el detalle de una póliza
- **THEN** la tarjeta lateral no muestra las filas de comisión, retenciones ni comisión neta
- **AND** el API entrega `pct_comision`, `valor_comision`, las retenciones y `comision_neta` en `null`

### Requirement: Tomador y asegurado

La pestaña "Tomador y asegurado" DEBE (MUST) mostrar nombre, documento y tipo de persona del
tomador y del asegurado, la relación entre ellos y los datos del beneficiario oneroso cuando el
ramo lo exige.

#### Scenario: Pestaña con ambos y su relación

- **WHEN** el asesor abre la pestaña "Tomador y asegurado" de una póliza con un asegurado distinto del tomador
- **THEN** ve nombre y documento de ambos y la relación entre ellos
- **AND** si el ramo exige beneficiario oneroso, ve su nombre, documento y si va en la remisión

### Requirement: Beneficiario oneroso no aplicable

Si el ramo de la póliza exige o no beneficiario oneroso lo DEBE (MUST) decidir la marca "Admite
beneficiario oneroso" del ramo principal de ese ramo, configurable en Configuración (HU-005), y no
una lista fija en el código. Cuando el ramo de la póliza no exige beneficiario oneroso, el bloque
DEBE mostrar "No aplica" en lugar de datos vacíos.

#### Scenario: Ramo que no lo exige

- **WHEN** el asesor abre "Tomador y asegurado" de una póliza de un ramo que no exige beneficiario oneroso
- **THEN** el bloque del beneficiario muestra "No aplica"

#### Scenario: La marca del ramo principal cambia

- **WHEN** el administrador apaga "Admite beneficiario oneroso" en el ramo principal de una póliza que lo mostraba
- **THEN** el bloque del beneficiario de esa póliza muestra "No aplica"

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

Al abrir un identificador que no existe el sistema DEBE (MUST)
mostrar "Póliza no encontrada" con un enlace al listado, sin error técnico.

#### Scenario: Identificador que no existe

- **WHEN** el asesor abre `/polizas/{id}` con un id que no existe
- **THEN** ve "Póliza no encontrada" con enlace al listado

### Requirement: Edición limitada a las pólizas propias

Las acciones Editar y Renovar DEBEN (MUST) aparecer sólo cuando el usuario puede editar esa póliza:
el Administrador, Cobros y el Técnico cualquiera (HU-049), y el Asesor comercial ninguna. El backend
DEBE verificarlo con la matriz de permisos; el alcance «Propias» (sólo las pólizas donde figura como
asesor asignado) sigue disponible en la matriz para un perfil que lo tenga.

#### Scenario: Asesor con una póliza propia y una ajena

- **WHEN** un asesor abre una póliza donde es el asesor asignado y otra de otro asesor
- **THEN** no ve "Editar" ni "Renovar" en ninguna
- **AND** un usuario Técnico sí los ve en ambas

### Requirement: Cadena de renovaciones en el detalle

El detalle de una póliza DEBE (MUST) mostrar de qué póliza es renovación y por cuál fue renovada,
con enlaces, para consultar la cadena de vigencias (HU-016 RN-2).

#### Scenario: Póliza renovada y su renovación

- **WHEN** el usuario abre una póliza renovada y luego su renovación
- **THEN** la primera muestra "Renovada por" con el número de la segunda y la segunda "Renovación de" con el número de la primera

### Requirement: Observaciones de la póliza

El detalle de la póliza DEBE (MUST) mostrar sus observaciones (o «Sin observaciones») y quien
puede editar la póliza DEBE poder cambiarlas después; texto libre de hasta 2000 caracteres. Cada
cambio DEBE quedar en el historial como una edición con el texto anterior y el nuevo. Quien no
puede editar la póliza NO DEBE ver la acción y el API DEBE responder `403`.

#### Scenario: Editar las observaciones

- **WHEN** el asesor dueño de la póliza edita sus observaciones y guarda
- **THEN** el detalle muestra el texto nuevo y el historial registra la edición con el texto anterior y el nuevo

#### Scenario: Sin permiso de edición

- **WHEN** un usuario que no puede editar la póliza intenta cambiar sus observaciones por el API
- **THEN** la acción no aparece en el detalle y el API responde `403`
