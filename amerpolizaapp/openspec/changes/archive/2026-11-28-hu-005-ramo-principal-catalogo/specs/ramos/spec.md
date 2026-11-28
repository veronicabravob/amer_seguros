## MODIFIED Requirements

### Requirement: Registro de ramo con subramo

El sistema DEBE (MUST) permitir a un usuario con rol Administrador registrar un ramo eligiendo un ramo
principal del catálogo configurable de ramos principales y escribiendo un subramo. El formulario
DEBE ofrecer sólo los ramos principales activos. El ramo nuevo DEBE quedar activo y aparecer en el
listado con su fecha de creación. Un ramo principal que no existe en el catálogo, o que está
inactivo, DEBE rechazarse con `422` en el campo `ramo_principal`; un ramo existente DEBE conservar
su ramo principal aunque éste se haya inactivado después.

La respuesta del ramo DEBE incluir `ramo_principal_id` y el nombre del ramo principal en
`ramo_principal`.

#### Scenario: Alta con ramo principal y subramo

- **WHEN** el administrador selecciona un ramo principal, escribe un subramo y guarda
- **THEN** el sistema responde `201` con el ramo activo, su `ramo_principal_id` y el nombre en `ramo_principal`
- **AND** el ramo aparece en el listado con la fecha de creación del día

#### Scenario: Ramo principal fuera de la lista

- **WHEN** se envía `POST /api/ramos` con un ramo principal que no está en el catálogo
- **THEN** el sistema responde `422` señalando el campo `ramo_principal`

#### Scenario: Ramo principal inactivo en un ramo nuevo

- **WHEN** se envía `POST /api/ramos` con un ramo principal inactivo
- **THEN** el sistema responde `422` con el mensaje "El ramo principal <nombre> está inactivo"

## ADDED Requirements

### Requirement: Ramos principales configurables

El sistema DEBE (MUST) permitir administrar en Configuración los ramos principales (líneas de
negocio) con el contrato de los catálogos simples en `/api/parametros/ramos-principales`: crear,
editar, activar o inactivar y eliminar. El nombre DEBE ser único sin distinguir mayúsculas,
acentos ni espacios sobrantes. Consultar DEBE requerir `ramos.ver` y escribir `ramos.gestionar`.
Un ramo principal con ramos NO DEBE eliminarse (`409 en_uso`): sólo se inactiva. Inactivarlo DEBE
permitirse; sus ramos siguen funcionando, deja de ofrecerse en ramos nuevos y la pantalla DEBE
advertir cuántos ramos lo usan. Una base nueva o migrada DEBE tener las ocho líneas del prototipo.

#### Scenario: Crear un ramo principal y usarlo en un ramo

- **WHEN** el administrador crea el ramo principal "Hogar" en Configuración y luego registra un ramo eligiéndolo
- **THEN** el ramo se crea con ese ramo principal y el listado de ramos lo muestra

#### Scenario: Nombre repetido

- **WHEN** el administrador crea un ramo principal con el nombre de uno existente escrito con otras mayúsculas o sin acentos
- **THEN** el sistema responde `409` con el código `nombre_duplicado`

#### Scenario: Ramo principal inactivo no se ofrece

- **WHEN** el administrador inactiva un ramo principal y abre el alta de un ramo
- **THEN** ese ramo principal no aparece entre las opciones

#### Scenario: Ramo principal con ramos

- **WHEN** el administrador intenta eliminar un ramo principal que usan ramos
- **THEN** el sistema responde `409` con el código `en_uso` y un mensaje que indica inactivarlo
- **AND** al inactivarlo, la pantalla advierte cuántos ramos lo usan y lo inactiva

#### Scenario: Sólo el administrador modifica los ramos principales

- **WHEN** un usuario sin `ramos.gestionar` envía `POST /api/parametros/ramos-principales`
- **THEN** el sistema responde `403` con el código `sin_permiso`

#### Scenario: Conversión de los datos existentes

- **WHEN** se aplica la migración a una base con ramos cuyo ramo principal era texto
- **THEN** cada ramo queda enlazado al ramo principal de ese nombre y se conserva la unicidad ramo principal + subramo

### Requirement: Beneficiario oneroso por ramo principal

Cada ramo principal DEBE (MUST) tener la marca "Admite beneficiario oneroso", editable en
Configuración. Las pólizas de los ramos de un ramo principal con la marca DEBEN pedir el
beneficiario oneroso (HU-013 CA-4). Las ocho líneas del prototipo DEBEN quedar con la marca
encendida en Autos/Vehículos y Cumplimiento y apagada en las demás.

#### Scenario: La marca decide el beneficiario oneroso

- **WHEN** el administrador enciende "Admite beneficiario oneroso" en un ramo principal
- **THEN** el detalle de las pólizas de sus ramos muestra el bloque del beneficiario oneroso
- **AND** al apagarla, el bloque muestra "No aplica"

### Requirement: Importación de los ramos principales del sistema anterior

La importación desde Excel DEBE (MUST) llevar cada RAMO PRINCIPAL del origen a un ramo principal
de la aplicación, uno a uno: reutilizar el existente con el mismo nombre sin distinguir mayúsculas
ni acentos o crearlo con el nombre en mayúsculas iniciales, conservando el subramo del origen. Un
ramo principal creado DEBE admitir beneficiario oneroso si su nombre habla de autos, vehículos o
cumplimiento, y el reporte DEBE anotar cada ramo principal creado con esa marca.

#### Scenario: Línea del origen sin equivalente

- **WHEN** el origen trae el ramo principal "SEGUROS DE ACCIDENTES" con el subramo "MANEJO SECTOR OFICIAL"
- **THEN** la importación crea el ramo principal "Seguros de Accidentes" sin beneficiario oneroso
- **AND** el ramo queda con el subramo "MANEJO SECTOR OFICIAL" en esa línea
