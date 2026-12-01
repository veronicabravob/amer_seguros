## ADDED Requirements

### Requirement: Cuenta sin vendedor en el asistente

Cuando la persona que emite no tiene ningún vendedor que asignar, el paso 4 del asistente DEBE
(MUST) mostrar un mensaje claro en lugar de un selector vacío: al Asesor comercial, «Tu cuenta no
está enlazada a un vendedor. Pide al Administrador que la enlace en Configuración › Usuarios.»; al
Administrador, que no hay vendedores activos y se crean en Configuración › Vendedores. La regla de
que el Asesor comercial sólo asigna el vendedor enlazado a su cuenta no cambia.

#### Scenario: Comercial sin vendedor enlazado

- **WHEN** un Asesor comercial sin vendedor enlazado llega al paso 4 del asistente
- **THEN** ve «Tu cuenta no está enlazada a un vendedor. Pide al Administrador que la enlace en Configuración › Usuarios.» y no un selector vacío
