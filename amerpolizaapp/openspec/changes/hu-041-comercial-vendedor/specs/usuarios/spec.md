## ADDED Requirements

### Requirement: Vendedor automático del Asesor comercial

Al crear una cuenta con el perfil «Asesor comercial», o al cambiarle el perfil a «Asesor
comercial» a una cuenta sin vendedor, el sistema DEBE (MUST) exigir el tipo (cédula de
ciudadanía, cédula de extranjería o pasaporte) y el número de documento de la persona y, en la
misma operación, dejar la cuenta enlazada a su vendedor: si ya existe un vendedor activo con ese
documento y sin cuenta, DEBE enlazarlo sin crear otro; si no existe, DEBE crearlo activo, como
persona natural, con el nombre, el correo, el celular y la sede de la cuenta y el esquema de
comisión en 0 %. Al crearlo, la pantalla DEBE avisar «Se creó el vendedor; completa su comisión en
Configuración › Vendedores» con un enlace a su ficha. Si el vendedor de ese documento ya tiene
otra cuenta o está inactivo, o el documento falta o no es válido, NI la cuenta NI el vendedor DEBEN
guardarse y el error DEBE quedar en el campo del documento. Al editar, el formulario DEBE mostrar
el vendedor enlazado con un enlace a su ficha y permitir cambiarlo escribiendo otro documento. Los
demás perfiles no crean vendedor. Sólo el Administrador gestiona cuentas (`403` para los demás).

#### Scenario: Crear la cuenta del comercial crea su vendedor

- **WHEN** el Administrador crea una cuenta «Asesor comercial» con cédula
- **THEN** la cuenta queda enlazada a un vendedor nuevo, activo, con el nombre y la sede de la cuenta y comisión 0 %
- **AND** el listado de usuarios avisa «Se creó el vendedor … completa su comisión en Configuración › Vendedores» con enlace a su ficha
- **AND** esa persona puede asignarse su vendedor al emitir una póliza

#### Scenario: Documento de un vendedor sin cuenta

- **WHEN** el Administrador crea una cuenta «Asesor comercial» con el documento de un vendedor activo que no tiene cuenta
- **THEN** la cuenta queda enlazada a ese vendedor y no se crea otro

#### Scenario: Documento de un vendedor con otra cuenta

- **WHEN** el Administrador crea una cuenta «Asesor comercial» con el documento de un vendedor que ya está enlazado a otra cuenta
- **THEN** el formulario muestra «El vendedor con este documento ya está enlazado a otra cuenta» en el campo del documento
- **AND** la cuenta no se crea

#### Scenario: Cambiar el perfil a Asesor comercial

- **WHEN** el Administrador cambia a «Asesor comercial» el perfil de una cuenta sin vendedor
- **THEN** el formulario pide el documento y, al guardar, la cuenta queda enlazada a su vendedor

### Requirement: La cuenta y su vendedor se mantienen al día

Al editar una cuenta enlazada a un vendedor persona natural, el sistema DEBE (MUST) copiar al
vendedor el nombre, el correo, el celular y la sede que cambien en la cuenta; los datos que no
cambian en la cuenta NO DEBEN sobrescribir los del vendedor, y un vendedor persona jurídica NO
DEBE modificarse. Desactivar la cuenta o cambiarle el perfil NO DEBE desactivar ni desenlazar su
vendedor, para no afectar sus pólizas ni sus comisiones.

#### Scenario: Cambio de nombre de la cuenta

- **WHEN** el Administrador cambia el nombre de la cuenta de un comercial y guarda
- **THEN** su vendedor queda con el nombre nuevo

#### Scenario: Desactivar la cuenta del comercial

- **WHEN** el Administrador desactiva la cuenta de un comercial
- **THEN** su vendedor sigue activo y enlazado a la cuenta

### Requirement: Comerciales sin vendedor

El listado de usuarios DEBE (MUST) señalar las cuentas «Asesor comercial» que no tienen un vendedor
activo enlazado (y por eso no pueden emitir pólizas): «Sin vendedor» si no tienen ninguno y
«Vendedor inactivo» si el enlazado está inactivo. La etiqueta DEBE llevar al formulario de la
cuenta, donde se completa el documento para crear o enlazar el vendedor.

#### Scenario: Completar el vendedor desde el listado

- **WHEN** el Administrador pulsa la etiqueta «Sin vendedor» de un comercial, escribe su documento y guarda
- **THEN** la cuenta queda enlazada a su vendedor y la etiqueta deja de aparecer

### Requirement: Enlace de los comerciales existentes

Un comando DEBE (MUST) enlazar a su vendedor las cuentas «Asesor comercial» que ya existían sin él,
buscando entre los vendedores activos sin cuenta uno con el mismo correo o, si no, con el mismo
nombre (sin distinguir mayúsculas ni acentos). Sólo DEBE enlazar cuando la coincidencia es única
para la cuenta y el vendedor no coincide con otra cuenta; las demás DEBEN listarse como pendientes
con su motivo. Por omisión DEBE simular sin guardar; con `--aplicar` guarda. Repetirlo es seguro.

#### Scenario: Coincidencia única

- **WHEN** se corre `enlazar_vendedores --aplicar` y un comercial sin vendedor tiene el correo o el nombre de un único vendedor activo sin cuenta
- **THEN** la cuenta queda enlazada a ese vendedor

#### Scenario: Coincidencias ambiguas o ausentes

- **WHEN** varios vendedores coinciden con la cuenta, el vendedor coincide con varias cuentas o no hay ninguno
- **THEN** la cuenta queda pendiente, con el motivo, y no se enlaza
