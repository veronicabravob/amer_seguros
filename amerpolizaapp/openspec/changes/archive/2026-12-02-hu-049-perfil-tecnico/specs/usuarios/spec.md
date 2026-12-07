## MODIFIED Requirements

### Requirement: Creación de una cuenta

El sistema DEBE (MUST) permitir al Administrador crear una cuenta con nombre, correo, nombre de
usuario, contraseña, perfil (Administrador, Asesor comercial, Cobros o Técnico) y sede. La
cuenta DEBE quedar activa y aparecer en el listado. Ninguna respuesta del API DEBE incluir la
contraseña ni su hash. Los demás perfiles NO DEBEN poder consultar ni modificar cuentas (`403`).

#### Scenario: Alta con perfil y sede válidos

- **WHEN** el Administrador guarda nombre, correo, nombre de usuario, contraseña, confirmación, perfil y sede válidos
- **THEN** el sistema responde `201` con la cuenta en estado `Activo`, sin contraseña en la respuesta
- **AND** la cuenta aparece en el listado de usuarios
- **AND** la persona puede iniciar sesión con su correo y esa contraseña

#### Scenario: Un perfil distinto de Administrador no gestiona cuentas

- **WHEN** un Asesor comercial, un usuario de Cobros o un Técnico consulta o intenta crear cuentas
- **THEN** el sistema responde `403`
