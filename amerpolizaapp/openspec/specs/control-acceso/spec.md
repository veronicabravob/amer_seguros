# Control de acceso

## Purpose
Define qué puede ver y hacer cada perfil de la agencia (Administrador, Asesor comercial, Cobros,
Recepción) mediante una matriz única de acciones validada en el backend, que audita los intentos
denegados y oculta los valores de comisión a quien no puede verlos.

## Requirements

### Requirement: Alcance del perfil Administrador

El Administrador DEBE (MUST) tener todas las acciones de la matriz: ve y opera todos los módulos,
incluida Configuración, y ve los valores de comisión.

#### Scenario: Ingreso de un administrador

- **WHEN** un usuario con perfil Administrador inicia sesión
- **THEN** `GET /api/auth/me` incluye en `acciones` todas las acciones de la matriz
- **AND** el menú muestra Inicio, Clientes, Pólizas y Configuración
- **AND** puede crear registros en los catálogos de Configuración

### Requirement: Alcance del perfil Asesor comercial

El Asesor comercial DEBE (MUST) ver Inicio, Clientes y Pólizas, crear clientes y pólizas, y editar
sólo las pólizas donde figura como asesor. NO DEBE ver Configuración ni los valores de comisión.

#### Scenario: Asesor sin Configuración y con edición limitada a sus pólizas

- **WHEN** un asesor comercial inicia sesión
- **THEN** el menú muestra Inicio, Clientes y Pólizas, y no Configuración
- **AND** ve el botón "Crear póliza"
- **AND** la verificación de `polizas.editar` le permite una póliza donde es el asesor y le niega una de otro asesor

### Requirement: Alcance del perfil Cobros

El perfil Cobros DEBE (MUST) consultar pólizas y la bitácora de cobro y registrar gestiones de
cobro, sin crear ni editar pólizas ni clientes.

#### Scenario: Lectura de pólizas y registro de gestiones de cobro

- **WHEN** un usuario de Cobros inicia sesión
- **THEN** `acciones` incluye `polizas.ver`, `cobros.ver` y `cobros.registrar`, y no `polizas.crear` ni `polizas.editar`
- **AND** en Pólizas no ve los botones "Crear póliza", "Editar" ni "Renovar"
- **AND** al abrir `/polizas/nueva` la interfaz muestra "No tienes permiso para esta sección"

### Requirement: Alcance del perfil Recepción

Recepción DEBE (MUST) poder crear y consultar clientes y consultar pólizas, sin editar ni crear
pólizas y sin ver valores de comisión.

#### Scenario: Clientes y consulta de pólizas sin ver comisiones

- **WHEN** un usuario de Recepción inicia sesión
- **THEN** ve el botón "Crear cliente" y no el botón "Crear póliza"
- **AND** el detalle de una póliza no muestra la fila de comisión
- **AND** `GET /api/ramos` le devuelve las comisiones sin porcentaje ni gastos (`null`)

### Requirement: Denegación de acceso directo

Los permisos DEBEN (MUST) validarse en el backend en cada endpoint: ocultar un botón o un ítem del
menú no es control de acceso. Una ruta de la interfaz sin permiso DEBE mostrar "No tienes permiso
para esta sección" y el endpoint correspondiente DEBE responder `403` con código `sin_permiso`.

#### Scenario: Ruta o endpoint sin permiso responde 403

- **WHEN** un usuario sin permiso abre `/configuracion/aseguradoras` o llama a `POST /api/aseguradoras`
- **THEN** la interfaz muestra "No tienes permiso para esta sección"
- **AND** el API responde `403` con código `sin_permiso` y no crea nada

### Requirement: Auditoría de intentos denegados

Todo intento denegado por el API DEBE (MUST) quedar registrado en la bitácora con el usuario, la
acción solicitada, el método y la ruta.

#### Scenario: Un intento denegado queda en la bitácora

- **WHEN** un asesor comercial llama a `POST /api/sedes`
- **THEN** el sistema responde `403`
- **AND** la bitácora tiene un evento `acceso_denegado` atribuido a ese usuario con la acción `sedes.gestionar`

### Requirement: Comisiones sólo para el Administrador

Los valores de comisión DEBEN (MUST) ser visibles sólo para perfiles con `comisiones.ver`
(Administrador). Para los demás, el API NO DEBE entregarlos y la interfaz DEBE ocultar sus
campos, no mostrarlos vacíos.

#### Scenario: El administrador ve las comisiones

- **WHEN** el Administrador consulta `GET /api/ramos` o el detalle de una póliza
- **THEN** cada comisión trae su porcentaje y sus gastos
- **AND** el detalle de la póliza muestra la fila de comisión
