## ADDED Requirements

### Requirement: Representante legal de la empresa

El sistema DEBE (MUST) permitir registrar, para un cliente Empresa o Consorcio, los datos de su
representante legal, todos opcionales: nombre completo, tipo de documento (cédula de ciudadanía por
omisión, cédula de extranjería o pasaporte), número de documento y fecha de nacimiento. Se DEBEN
pedir en una sección «Representante legal» del alta (también al retomar un borrador) y de la
edición, y DEBEN mostrarse en la ficha del cliente. El documento DEBE cumplir el formato de su tipo
(las mismas reglas del documento del cliente) y NO DEBE exigirse único. La fecha de nacimiento NO
DEBE ser futura y el representante DEBE ser mayor de edad (18 años). Si se escribe el documento o
la fecha, el nombre es obligatorio al crear o guardar el cliente (un borrador no lo exige). Un
cliente Persona NO DEBE (MUST NOT) mostrar ni guardar datos de representante legal. Los cambios de
estos datos DEBEN quedar en la actividad del cliente como los de cualquier otro campo.

#### Scenario: Crear una empresa con su representante legal

- **WHEN** el asesor crea un cliente Empresa con el nombre, la cédula y la fecha de nacimiento de su representante legal
- **THEN** el cliente se crea y su ficha muestra el bloque «Representante legal» con esos datos y la cédula con puntos

#### Scenario: Empresa sin representante

- **WHEN** el asesor crea un cliente Empresa sin llenar la sección del representante legal
- **THEN** el cliente se crea y la ficha indica que no tiene representante legal registrado

#### Scenario: Persona sin representante

- **WHEN** el asesor abre el alta o la edición de un cliente Persona
- **THEN** el formulario no muestra la sección «Representante legal»
- **AND** si la entrada trae datos de representante para una persona, el sistema no los guarda

#### Scenario: Representante menor de edad o con fecha futura

- **WHEN** la fecha de nacimiento del representante es futura o de alguien menor de 18 años
- **THEN** el sistema no guarda y lo indica en el campo de la fecha

#### Scenario: Documento del representante con formato no válido

- **WHEN** la cédula del representante tiene letras o menos de 5 dígitos
- **THEN** el sistema no guarda y lo indica en el campo del documento del representante

#### Scenario: Documento sin nombre

- **WHEN** se escribe el documento o la fecha del representante pero no su nombre y se crea el cliente
- **THEN** el sistema pide el nombre del representante legal

#### Scenario: Cambiar el representante queda en la actividad

- **WHEN** el asesor edita el nombre del representante legal de una empresa y guarda
- **THEN** la ficha muestra el nuevo nombre
- **AND** la actividad del cliente registra el cambio con el valor anterior y el nuevo

## MODIFIED Requirements

### Requirement: Búsqueda por nombre, documento o correo

El sistema DEBE (MUST) filtrar los clientes cuyo nombre, documento o correo contengan el texto
buscado, sin distinguir mayúsculas ni acentos. En el documento DEBEN ignorarse los puntos y el
guion. Una empresa o consorcio DEBE encontrarse también por el número de documento de su
representante legal (no por su nombre).

#### Scenario: Texto parcial sin distinguir mayúsculas

- **WHEN** el asesor escribe en el buscador una parte del nombre en otras mayúsculas o sin tilde
- **THEN** la tabla muestra sólo los clientes cuyo nombre, documento o correo contienen ese texto

#### Scenario: Búsqueda por documento sin puntos

- **WHEN** el asesor busca los dígitos de un documento sin los puntos
- **THEN** la tabla muestra el cliente con ese documento

#### Scenario: Búsqueda por la cédula del representante legal

- **WHEN** el asesor busca los dígitos de la cédula del representante legal de una empresa
- **THEN** la tabla muestra esa empresa
