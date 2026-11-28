# Usuarios

## Purpose
Permite al Administrador crear, editar, listar, filtrar, activar y desactivar las cuentas del
equipo de la agencia, con una política de contraseña, correo y nombre de usuario únicos, una sede
obligatoria y la garantía de que nunca se queda sin administradores activos.

## Requirements

### Requirement: Creación de una cuenta

El sistema DEBE (MUST) permitir al Administrador crear una cuenta con nombre, correo, nombre de
usuario, contraseña, perfil (Administrador, Asesor comercial, Cobros o Recepción) y sede. La
cuenta DEBE quedar activa y aparecer en el listado. Ninguna respuesta del API DEBE incluir la
contraseña ni su hash. Los demás perfiles NO DEBEN poder consultar ni modificar cuentas (`403`).

#### Scenario: Alta con perfil y sede válidos

- **WHEN** el Administrador guarda nombre, correo, nombre de usuario, contraseña, confirmación, perfil y sede válidos
- **THEN** el sistema responde `201` con la cuenta en estado `Activo`, sin contraseña en la respuesta
- **AND** la cuenta aparece en el listado de usuarios
- **AND** la persona puede iniciar sesión con su correo y esa contraseña

#### Scenario: Un perfil distinto de Administrador no gestiona cuentas

- **WHEN** un Asesor comercial consulta o intenta crear cuentas
- **THEN** el sistema responde `403`

### Requirement: Política y confirmación de contraseña

La contraseña DEBE (MUST) tener al menos 8 caracteres, con letras y números, y no ser una
contraseña común. Al crear una cuenta la confirmación DEBE coincidir con la contraseña. Si no se
cumple, el sistema NO DEBE crear la cuenta y DEBE señalar el campo con el error.

#### Scenario: Contraseña y confirmación distintas

- **WHEN** el Administrador guarda una cuenta cuya confirmación no coincide con la contraseña
- **THEN** el sistema responde `422` con el campo `password_confirmacion` marcado
- **AND** la interfaz señala el campo de confirmación y no crea la cuenta

#### Scenario: Contraseña sin números

- **WHEN** el Administrador guarda una cuenta con una contraseña de sólo letras
- **THEN** el sistema responde `422` con el campo `password` marcado y no crea la cuenta

### Requirement: Unicidad de correo y nombre de usuario

El correo (sin distinguir mayúsculas) y el nombre de usuario DEBEN (MUST) ser únicos. Ante un
valor repetido el sistema NO DEBE guardar y DEBE indicar cuál de los dos está repetido.

#### Scenario: Correo o nombre de usuario repetido

- **WHEN** el Administrador guarda una cuenta con un correo que ya existe
- **THEN** el sistema responde `409` con el campo `correo` marcado
- **WHEN** guarda una cuenta con un nombre de usuario que ya existe
- **THEN** el sistema responde `409` con el campo `nombre_usuario` marcado

### Requirement: Listado con búsqueda y filtro por perfil

El listado DEBE (MUST) mostrar nombre, correo, perfil, sede y estado de cada cuenta, permitir
buscar por nombre (sin distinguir mayúsculas ni acentos), correo o nombre de usuario, y filtrar
por perfil.

#### Scenario: Selección de "Asesor comercial"

- **WHEN** el Administrador filtra el listado por "Asesor comercial"
- **THEN** el listado muestra sólo cuentas con ese perfil

### Requirement: Edición de una cuenta

El Administrador DEBE (MUST) poder editar nombre, correo, nombre de usuario, teléfono, perfil y
sede de una cuenta. La contraseña es opcional en la edición: si se envía, DEBE cumplir la
política; si no, se conserva la actual.

#### Scenario: Cambio de sede de una cuenta

- **WHEN** el Administrador cambia la sede de una cuenta y guarda
- **THEN** el sistema responde `200` con la sede nueva
- **AND** el conteo de usuarios de ambas sedes se actualiza

### Requirement: Desactivación de cuenta

El Administrador DEBE (MUST) poder desactivar y reactivar una cuenta. Una cuenta desactivada NO
DEBE poder iniciar sesión y sus sesiones abiertas DEBEN dejar de valer; su historial y la
atribución de sus registros DEBEN conservarse.

#### Scenario: Cuenta desactivada intenta ingresar

- **GIVEN** el Administrador desactivó una cuenta
- **WHEN** esa persona intenta iniciar sesión con credenciales correctas
- **THEN** el sistema responde `403` "Tu cuenta está inactiva, contacta al administrador"
- **AND** la cuenta sigue en el listado con estado `Inactivo`

### Requirement: Protección del último administrador

El sistema NO DEBE (MUST NOT) permitir que deje de haber al menos un Administrador activo: no se
puede desactivar ni cambiar de perfil al único Administrador activo.

#### Scenario: Intento de desactivar al único administrador activo

- **WHEN** el Administrador intenta desactivar la única cuenta de Administrador activa
- **THEN** el sistema responde `409` y la cuenta sigue activa
- **AND** la interfaz muestra el motivo
