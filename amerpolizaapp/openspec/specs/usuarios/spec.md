# Usuarios

## Purpose
Permite al Administrador crear, editar, listar, filtrar, activar y desactivar las cuentas del
equipo de la agencia, con una política de contraseña, correo y nombre de usuario únicos, una sede
obligatoria y la garantía de que nunca se queda sin administradores activos.

## Requirements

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
