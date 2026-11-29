# Navegación

## Purpose
Define cómo se mueve un usuario autenticado por AMER Pólizas: qué sección del menú aparece activa,
a dónde llevan la raíz y las rutas desconocidas, qué identidad del usuario y de la agencia muestra
el marco de la aplicación, y qué secciones ve y puede abrir según los permisos de su rol.

## Requirements

### Requirement: Marcado de la sección activa

El menú lateral DEBE (MUST) resaltar como activo el ítem de la sección en la que está el usuario, tanto en
la ruta de la sección (`/polizas`) como en cualquiera de sus rutas hijas (`/polizas/PZ001`,
`/polizas/nueva`), y sólo ese ítem.

Cambiar de sección desde el menú DEBE resolverse del lado del cliente, sin recargar la página
completa (RN-1).

#### Scenario: Ruta hija de /polizas resalta el ítem del menú

- **WHEN** un usuario con sesión abre `/polizas/PZ001`
- **THEN** el ítem "Pólizas" del menú aparece resaltado como activo
- **AND** ningún otro ítem del menú aparece activo

#### Scenario: Recorrido por las secciones sin recargar la página

- **WHEN** un usuario con permiso sobre las cinco secciones pulsa en el menú, una tras otra, Inicio, Clientes, Pólizas, Cobros y Configuración
- **THEN** en cada paso la ruta cambia a la de la sección y su ítem aparece activo
- **AND** la página no se recarga en ningún paso

### Requirement: Redirección por defecto

Con sesión activa, la raíz `/` DEBE (MUST) llevar al usuario a `/dashboard`. Sin sesión, la raíz sigue
llevando a `/login` (capacidad `autenticacion`).

#### Scenario: Apertura de /

- **WHEN** un usuario con sesión abre `/`
- **THEN** el sistema lo lleva a `/dashboard`
- **AND** el ítem "Inicio" del menú aparece activo

### Requirement: Ruta inexistente

Con sesión activa, cualquier ruta que no corresponda a una pantalla de la aplicación DEBE (MUST) llevar a
`/dashboard`, mostrando el marco de la aplicación y el contenido del tablero; NUNCA una pantalla en
blanco. Sin sesión, una ruta desconocida sigue llevando a `/login`.

#### Scenario: Ruta desconocida sin pantalla en blanco

- **WHEN** un usuario con sesión abre una ruta que no existe, como `/una-ruta-que-no-existe`
- **THEN** el sistema lo lleva a `/dashboard`
- **AND** se ven la barra lateral, la barra superior y el contenido del tablero

### Requirement: Identidad del usuario y de la agencia

Con sesión activa, el pie de la barra lateral DEBE (MUST) mostrar el nombre y el rol del usuario
autenticado, y la barra superior DEBE mostrar el nombre de la agencia. Ambos datos DEBEN venir de
`GET /api/auth/me`, que DEBE incluir en el usuario los campos `agencia` (texto), `permisos` (lista
de secciones) y `acciones` (lista de acciones `"<modulo>.<accion>"` del rol, HU-020); la respuesta
de `POST /api/auth/login` DEBE traer el usuario con la misma forma.

#### Scenario: Sesión activa muestra nombre, rol y agencia

- **WHEN** un usuario inicia sesión y llega a `/dashboard`
- **THEN** el pie de la barra lateral muestra su nombre y su rol
- **AND** la barra superior muestra el nombre de la agencia

#### Scenario: Los datos de la sesión incluyen agencia y permisos

- **WHEN** se pide `GET /api/auth/me` con una sesión válida
- **THEN** el sistema responde `200` con `{nombre, correo, rol, sede, estado, iniciales, agencia, permisos, acciones}`
- **AND** `permisos` es la lista de secciones (`dashboard`, `clientes`, `polizas`, `cobros`, `configuracion`) que el rol puede ver
- **AND** `acciones` es la lista de acciones que el rol tiene en la matriz de `control-acceso`

### Requirement: Menú según permisos

El menú lateral DEBE (MUST) armarse con los permisos del rol del usuario: un ítem sólo aparece si su
sección está en `permisos`, y un grupo del menú (Principal, Operación, Sistema) sin ítems visibles
no aparece. Los grupos y el orden de los ítems se conservan: Principal (Inicio, Clientes),
Operación (Pólizas, Cobros), Sistema (Configuración).

Ocultar el ítem NO es control de acceso: abrir por la ruta directa una sección (o cualquiera de sus
rutas hijas) sin permiso DEBE mostrar, dentro del marco de la aplicación, el mensaje "No tienes
permiso para esta sección" en lugar de la pantalla, sin redirigir. El backend sigue siendo quien
valida cada operación (HU-020).

#### Scenario: Rol sin acceso a Configuración

- **WHEN** un usuario cuyo rol no tiene permiso sobre Configuración inicia sesión
- **THEN** el menú muestra sólo las secciones de su rol (el asesor comercial: Inicio, Clientes, Pólizas y Cobros)
- **AND** no muestra el ítem "Configuración" ni el grupo "Sistema"

#### Scenario: Ruta directa sin permiso

- **WHEN** un usuario cuyo rol no tiene permiso sobre Configuración abre `/configuracion` o una ruta hija como `/configuracion/usuarios`
- **THEN** la aplicación muestra "No tienes permiso para esta sección" dentro del marco de la aplicación
- **AND** no muestra el contenido de Configuración
- **AND** la ruta del navegador no cambia

#### Scenario: Administrador ve todas las secciones

- **WHEN** un usuario con rol Administrador inicia sesión
- **THEN** el menú muestra Inicio, Clientes, Pólizas, Cobros y Configuración en sus grupos
- **AND** puede abrir `/configuracion`
- **AND** puede crear registros en los catálogos de Configuración
