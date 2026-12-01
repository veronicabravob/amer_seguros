## ADDED Requirements

### Requirement: Vendedor de la cuenta del Asesor comercial

El Administrador DEBE (MUST) poder, desde el formulario de la cuenta y en la misma operación de
guardarla (al crearla o al editarla), enlazar la cuenta a un vendedor: un vendedor activo que no
tenga otra cuenta enlazada, o un vendedor nuevo creado con los datos de la cuenta (nombre, sede,
correo y celular) más el tipo y el número de documento, como persona natural y con el esquema de
comisión en 0 % para completarlo después en Configuración › Vendedores. DEBE poder también cambiar
el vendedor enlazado o quitarlo. Una cuenta tiene a lo sumo un vendedor y un vendedor a lo sumo
una cuenta; enlazar uno nuevo desenlaza el anterior. Si el enlace falla (vendedor inexistente,
inactivo o con otra cuenta; documento vacío, de persona jurídica o ya registrado) la cuenta NO
DEBE guardarse y el error DEBE señalar el campo del vendedor. Al editar, el formulario DEBE
mostrar el vendedor enlazado con un enlace a su ficha. Sólo el Administrador enlaza (`403` para
los demás perfiles).

#### Scenario: Crear la cuenta del comercial con su vendedor

- **WHEN** el Administrador crea una cuenta «Asesor comercial» y en la sección Vendedor elige «Crear vendedor con los datos de la cuenta» con cédula
- **THEN** la cuenta queda creada y enlazada a un vendedor activo con el nombre y la sede de la cuenta y comisión 0 %
- **AND** esa persona, al emitir una póliza, tiene su vendedor asignado en el paso 4

#### Scenario: Enlazar un vendedor existente a una cuenta ya creada

- **WHEN** el Administrador edita una cuenta «Asesor comercial» sin vendedor, elige un vendedor activo sin cuenta y guarda
- **THEN** la cuenta queda enlazada a ese vendedor y el formulario muestra el vendedor con enlace a su ficha

#### Scenario: Documento del vendedor ya registrado

- **WHEN** el Administrador crea la cuenta pidiendo crear el vendedor con un documento que ya tiene otro vendedor
- **THEN** el sistema responde `409` «Ya existe un vendedor con este documento» en el campo del documento del vendedor
- **AND** la cuenta no se crea

#### Scenario: Vendedor con otra cuenta

- **WHEN** se pide enlazar un vendedor que ya está enlazado a otra cuenta o está inactivo
- **THEN** el sistema responde `422` en el campo del vendedor y nada cambia

### Requirement: Comerciales sin vendedor en el listado de usuarios

El listado de usuarios DEBE (MUST) señalar las cuentas «Asesor comercial» que no tienen un
vendedor activo enlazado (y por eso no pueden emitir pólizas): «Sin vendedor» si no tienen
ninguno y «Vendedor inactivo» si el enlazado está inactivo.

#### Scenario: Comercial sin vendedor

- **WHEN** el Administrador abre el listado de usuarios y hay un Asesor comercial sin vendedor enlazado
- **THEN** su fila muestra la etiqueta «Sin vendedor»
- **AND** las cuentas de otros perfiles y los comerciales con vendedor activo no la muestran
