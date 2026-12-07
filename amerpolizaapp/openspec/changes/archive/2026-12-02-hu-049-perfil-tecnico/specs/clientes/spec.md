## MODIFIED Requirements

### Requirement: Elección del tipo de cliente

Al crear un cliente, el sistema DEBE (MUST) ofrecer tres tipos: Persona (cédula), Empresa (NIT) y
Consorcio o unión temporal. Para Empresa y Consorcio el formulario DEBE abrirse con tipo de
documento NIT y NO DEBE mostrar los campos de persona natural (nombres, apellidos, fecha de
nacimiento, género, estado civil). Sólo los perfiles con `clientes.crear` (Administrador, Cobros y
Técnico, HU-049) DEBEN poder crear clientes, validar el documento y guardar, retomar, completar o
descartar borradores (`403` para los demás, incluido el Asesor comercial).

#### Scenario: Selección de "Cliente empresa"

- **WHEN** el asesor elige "Cliente empresa" en el modal de tipo
- **THEN** el formulario se abre con tipo de documento NIT
- **AND** los campos de persona natural no se muestran

### Requirement: Edición de datos del cliente

El sistema DEBE (MUST) permitir a los perfiles con `clientes.editar` (Administrador, Cobros y
Técnico, HU-049; el Asesor comercial no) editar los datos del cliente con las mismas reglas del alta
(mínimos, formato y unicidad del documento, correo válido, números no negativos). El cambio DEBE
persistirse, verse en la ficha y registrarse en la actividad del cliente. El tipo de cliente y el
estado NO DEBEN cambiarse desde la edición.

#### Scenario: Cambio de teléfono o correo

- **WHEN** el asesor cambia el teléfono o el correo del cliente y guarda
- **THEN** el sistema persiste el cambio y lo muestra en la ficha
- **AND** registra el evento en la actividad del cliente

### Requirement: Ciclo de estado del cliente

El sistema DEBE (MUST) permitir sólo las transiciones Prospecto → Cliente, Cliente → Inactivo e
Inactivo → Cliente, y DEBE rechazar cualquier otra. Sólo los perfiles con `clientes.editar`
(Administrador, Cobros y Técnico) DEBEN poder cambiar el estado. Un cliente Inactivo DEBE dejar de
aparecer en el selector de nuevas pólizas y DEBE conservarse en el histórico.

#### Scenario: Cambio de estado a Inactivo

- **WHEN** el asesor cambia el estado de un cliente a Inactivo
- **THEN** el cliente deja de aparecer en el selector de nuevas pólizas
- **AND** se conserva en el listado de inactivos y en su ficha

#### Scenario: Transición no permitida

- **WHEN** se intenta pasar un cliente a un estado que no está en las transiciones permitidas
- **THEN** el sistema lo rechaza y el estado no cambia
