## MODIFIED Requirements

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
- **AND** `permisos` es la lista de secciones (`dashboard`, `clientes`, `polizas`, `configuracion`) que el rol puede ver
- **AND** `acciones` es la lista de acciones que el rol tiene en la matriz de `control-acceso`

### Requirement: Menú según permisos

El menú lateral DEBE (MUST) armarse con los permisos del rol del usuario: un ítem sólo aparece si su
sección está en `permisos`, y un grupo del menú (Principal, Operación, Sistema) sin ítems visibles
no aparece. Los grupos y el orden de los ítems se conservan: Principal (Inicio, Clientes),
Operación (Pólizas), Sistema (Configuración).

Ocultar el ítem NO es control de acceso: abrir por la ruta directa una sección (o cualquiera de sus
rutas hijas) sin permiso DEBE mostrar, dentro del marco de la aplicación, el mensaje "No tienes
permiso para esta sección" en lugar de la pantalla, sin redirigir. El backend sigue siendo quien
valida cada operación (HU-020).

#### Scenario: Rol sin acceso a Configuración

- **WHEN** un usuario cuyo rol no tiene permiso sobre Configuración inicia sesión
- **THEN** el menú muestra Inicio, Clientes y Pólizas
- **AND** no muestra el ítem "Configuración" ni el grupo "Sistema"

#### Scenario: Ruta directa sin permiso

- **WHEN** un usuario cuyo rol no tiene permiso sobre Configuración abre `/configuracion` o una ruta hija como `/configuracion/usuarios`
- **THEN** la aplicación muestra "No tienes permiso para esta sección" dentro del marco de la aplicación
- **AND** no muestra el contenido de Configuración
- **AND** la ruta del navegador no cambia

#### Scenario: Administrador ve todas las secciones

- **WHEN** un usuario con rol Administrador inicia sesión
- **THEN** el menú muestra Inicio, Clientes, Pólizas y Configuración en sus grupos
- **AND** puede abrir `/configuracion`
