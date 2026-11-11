## MODIFIED Requirements

### Requirement: Bloqueo de cuenta inactiva

El sistema DEBE (MUST) negar el ingreso a una cuenta en estado `Inactivo` aunque las credenciales sean
correctas, respondiendo con el mensaje "Tu cuenta está inactiva, contacta al administrador", y NO
DEBE emitir token.

Una sesión abierta DEBE dejar de ser válida si la cuenta pasa a `Inactivo` mientras la sesión sigue
viva, ya sea porque el Administrador la desactiva desde la gestión de usuarios (HU-019) o por
cualquier otro cambio de estado.

#### Scenario: Credenciales correctas con cuenta inactiva

- **WHEN** un usuario en estado `Inactivo` envía su correo y su contraseña correctos
- **THEN** el sistema responde `403` con el mensaje "Tu cuenta está inactiva, contacta al administrador"
- **AND** no emite token de sesión

#### Scenario: La cuenta se desactiva con la sesión abierta

- **GIVEN** un usuario con una sesión válida en curso
- **WHEN** su cuenta pasa a estado `Inactivo` y hace una nueva petición al API
- **THEN** el sistema responde `401` y la interfaz lo lleva a `/login`
