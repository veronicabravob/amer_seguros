## ADDED Requirements

### Requirement: Edición de datos del cliente

El sistema DEBE (MUST) permitir a los roles Administrador, Asesor comercial y Recepción editar
los datos del cliente con las mismas reglas del alta (mínimos, formato y unicidad del documento,
correo válido, números no negativos). El cambio DEBE persistirse, verse en la ficha y registrarse
en la actividad del cliente. El tipo de cliente y el estado NO DEBEN cambiarse desde la edición.

#### Scenario: Cambio de teléfono o correo

- **WHEN** el asesor cambia el teléfono o el correo del cliente y guarda
- **THEN** el sistema persiste el cambio y lo muestra en la ficha
- **AND** registra el evento en la actividad del cliente

### Requirement: Documento no editable con pólizas

El sistema NO DEBE (MUST NOT) permitir cambiar el tipo o el número de documento de un cliente con
pólizas emitidas; DEBE responder indicando que se requiere una corrección administrativa. Sin
pólizas emitidas el documento se puede corregir.

#### Scenario: Intento de cambiar el documento

- **WHEN** el asesor intenta cambiar el número de documento de un cliente con pólizas emitidas
- **THEN** el sistema lo impide
- **AND** indica que debe solicitarse una corrección administrativa

### Requirement: Ciclo de estado del cliente

El sistema DEBE (MUST) permitir sólo las transiciones Prospecto → Cliente, Cliente → Inactivo e
Inactivo → Cliente, y DEBE rechazar cualquier otra. Sólo los roles Administrador y Asesor
comercial DEBEN poder cambiar el estado. Un cliente Inactivo DEBE dejar de aparecer en el
selector de nuevas pólizas y DEBE conservarse en el histórico.

#### Scenario: Cambio de estado a Inactivo

- **WHEN** el asesor cambia el estado de un cliente a Inactivo
- **THEN** el cliente deja de aparecer en el selector de nuevas pólizas
- **AND** se conserva en el listado de inactivos y en su ficha

#### Scenario: Transición no permitida

- **WHEN** se intenta pasar un cliente a un estado que no está en las transiciones permitidas
- **THEN** el sistema lo rechaza y el estado no cambia

### Requirement: Inactivación bloqueada

El sistema NO DEBE (MUST NOT) inactivar un cliente con pólizas vigentes y DEBE informar cuántas
pólizas vigentes tiene.

#### Scenario: Cliente con pólizas vigentes

- **WHEN** el asesor intenta inactivar un cliente con pólizas vigentes
- **THEN** el sistema lo impide
- **AND** informa cuántas pólizas vigentes tiene

### Requirement: Trazabilidad del cambio

Toda edición con cambios y todo cambio de estado DEBEN (MUST) quedar registrados con quién lo
hizo, cuándo y qué campos cambiaron, con su valor anterior y el nuevo.

#### Scenario: Cualquier guardado registra autor, fecha y campos

- **WHEN** el asesor guarda un cambio en el cliente
- **THEN** queda registrado quién lo hizo y cuándo
- **AND** qué campos cambiaron, con el valor anterior y el nuevo
