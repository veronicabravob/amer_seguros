# polizas Specification

## Purpose
Define cómo se consultan las pólizas de la agencia: el listado con su estado de vigencia calculado
contra la fecha del sistema, los filtros y las vistas, el detalle de cada póliza y el alcance de lo
que ve cada perfil y cada sede.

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

Los chips Todas, Vigentes, Por vencer, Vencidas y Nuevas DEBEN (MUST) mostrar su contador y
filtrar el listado. El encabezado DEBE indicar cuántas pólizas se muestran de cuántas hay, y el
conteo DEBE corresponder al total filtrado, no a la página.

#### Scenario: Chip "Por vencer"

- **WHEN** el asesor selecciona el chip "Por vencer"
- **THEN** la tabla muestra sólo pólizas cuyo vencimiento ocurre dentro de los próximos 30 días
- **AND** el encabezado indica cuántas de cuántas se muestran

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

### Requirement: Alcance del listado por perfil y sede

El listado y sus conteos DEBEN (MUST) limitarse a las pólizas que el usuario puede ver: el
Administrador ve las pólizas de todas las sedes; los demás perfiles, las de su sede. El API DEBE
rechazar sin sesión con `401`.

#### Scenario: Administrador y asesor de una sede

- **WHEN** la administradora y un asesor de la sede Tunja consultan `GET /api/polizas`
- **THEN** la administradora recibe las pólizas de todas las sedes
- **AND** el asesor recibe sólo las de la sede Tunja
