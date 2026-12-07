## MODIFIED Requirements

### Requirement: Sólo el administrador modifica los ramos

Consultar ramos DEBE (MUST) requerir sesión. Crear, editar, cambiar el estado y eliminar DEBEN
requerir `ramos.gestionar` (Administrador y Técnico, HU-049). Sin `comisiones.ver`, el formulario
del ramo NO DEBE mostrar el porcentaje ni los gastos por defecto de cada aseguradora; al guardar se
conservan los de las aseguradoras que ya tenía y las nuevas quedan en 0.

#### Scenario: Usuario sin rol administrador intenta crear un ramo

- **WHEN** un usuario con sesión sin `ramos.gestionar` (p. ej. un asesor comercial) envía `POST /api/ramos`
- **THEN** el sistema responde `403` con el código `sin_permiso` y no crea el ramo

#### Scenario: El Técnico agrega una aseguradora a un ramo

- **WHEN** un usuario Técnico agrega una segunda aseguradora a un ramo cuya principal tiene 12 % y guarda
- **THEN** la principal conserva el 12 % y la nueva queda con 0 %
