## MODIFIED Requirements

### Requirement: Alcance del perfil Administrador

El Administrador DEBE (MUST) tener todas las acciones de la matriz: ve y opera todos los módulos,
incluidos Cobros y Configuración, y ve los valores de comisión.

#### Scenario: Ingreso de un administrador

- **WHEN** un usuario con perfil Administrador inicia sesión
- **THEN** `GET /api/auth/me` incluye en `acciones` todas las acciones de la matriz
- **AND** el menú muestra Inicio, Clientes, Pólizas, Cobros y Configuración
- **AND** puede crear registros en los catálogos de Configuración

### Requirement: Alcance del perfil Asesor comercial

El Asesor comercial DEBE (MUST) ver Inicio, Clientes, Pólizas y Cobros, crear clientes y pólizas,
editar sólo las pólizas donde figura como asesor y consultar la cartera, la bitácora de cobro y
el listado Por cobrar en modo lectura (HU-029 CA-4, HU-033), sin registrar gestiones ni pagos. NO
DEBE ver Configuración ni los valores de comisión.

#### Scenario: Asesor sin Configuración y con edición limitada a sus pólizas

- **WHEN** un asesor comercial inicia sesión
- **THEN** el menú muestra Inicio, Clientes, Pólizas y Cobros, y no Configuración
- **AND** ve el botón "Crear póliza"
- **AND** la verificación de `polizas.editar` le permite una póliza donde es el asesor y le niega una de otro asesor
- **AND** `acciones` incluye `cobros.ver` y no `cobros.registrar`

### Requirement: Alcance del perfil Cobros

El perfil Cobros DEBE (MUST) consultar pólizas, la cartera, la bitácora de cobro y el listado Por
cobrar, y registrar gestiones y pagos, sin crear ni editar pólizas ni clientes.

#### Scenario: Lectura de pólizas y registro de gestiones de cobro

- **WHEN** un usuario de Cobros inicia sesión
- **THEN** `acciones` incluye `polizas.ver`, `cobros.ver` y `cobros.registrar`, y no `polizas.crear` ni `polizas.editar`
- **AND** el menú muestra la sección Cobros
- **AND** en Pólizas no ve los botones "Crear póliza", "Editar" ni "Renovar"
- **AND** al abrir `/polizas/nueva` la interfaz muestra "No tienes permiso para esta sección"
