# Ramos

## Purpose
Define los ramos y subramos con los que trabaja la agencia, cada uno con la comisión que paga cada
aseguradora asociada y con las marcas que afectan la liquidación de la póliza (IVA sobre gastos de
expedición) y la prospección (mapa de oportunidad). Es la configuración que después consume el
cálculo de la póliza.

## Requirements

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

### Requirement: Comisión por aseguradora

Un ramo DEBE (MUST) poder asociar varias aseguradoras, cada una con su porcentaje de comisión (decimal con
dos decimales entre 0 y 100) y sus gastos de expedición por defecto. La primera aseguradora de la
lista DEBE mostrarse como principal en el listado, acompañada del indicador "+N" con el número de
aseguradoras adicionales. Una misma aseguradora NO DEBE aparecer dos veces en el mismo ramo, y
sólo se DEBEN poder asociar aseguradoras activas. El porcentaje de cada aseguradora DEBE quedar
disponible para el cálculo de la póliza.

#### Scenario: Dos aseguradoras con porcentajes distintos

- **WHEN** el administrador asocia dos aseguradoras al mismo ramo con porcentajes de comisión distintos y guarda
- **THEN** el listado muestra la primera aseguradora y el indicador "+1"
- **AND** el detalle del ramo devuelve el porcentaje de cada aseguradora

#### Scenario: Comisión fuera de 0–100

- **WHEN** el administrador guarda una comisión menor que 0 o mayor que 100
- **THEN** el sistema rechaza el guardado con `422` y el mensaje "El porcentaje debe estar entre 0 y 100"

#### Scenario: Aseguradora repetida en el ramo

- **WHEN** el administrador asocia la misma aseguradora dos veces al mismo ramo
- **THEN** el sistema rechaza el guardado con `409` y el código `aseguradora_repetida`

### Requirement: Unicidad de la combinación

NO DEBEN (MUST NOT) existir dos ramos con el mismo ramo principal y el mismo subramo, sin distinguir
mayúsculas ni espacios sobrantes.

#### Scenario: Ramo principal + subramo repetido

- **WHEN** el administrador intenta crear un ramo con la misma combinación de ramo principal y subramo que uno existente
- **THEN** el sistema responde `409` con el código `ramo_duplicado`
- **AND** el formulario indica "Ya existe un ramo con este ramo principal y subramo"

### Requirement: IVA sobre gastos de expedición

El ramo DEBE (MUST) guardar la marca "Calcular IVA a gastos de expedición" y la marca "Mostrar en mapa de
oportunidad". La primera DEBE quedar disponible para que la liquidación de las pólizas nuevas del
ramo incluya el IVA sobre los gastos (el cálculo se especifica en HU-015).

#### Scenario: Marca activada y pólizas nuevas del ramo

- **WHEN** el administrador activa "Calcular IVA a gastos de expedición" y guarda el ramo
- **THEN** el detalle del ramo devuelve `calcular_iva_gastos = true`
- **AND** el listado muestra la marca de IVA en gastos de ese ramo

### Requirement: Búsqueda del listado

El listado DEBE (MUST) poder filtrarse por texto contenido en el subramo, en el ramo principal o en el
nombre de cualquiera de las aseguradoras asociadas, y DEBE separar los ramos activos de los
inactivos.

#### Scenario: Texto de nombre de ramo o de aseguradora

- **WHEN** el usuario escribe parte del nombre de un ramo o de una aseguradora en el buscador
- **THEN** el listado muestra sólo los ramos que coinciden por cualquiera de los dos campos

### Requirement: Edición de un ramo

El administrador DEBE (MUST) poder modificar un ramo existente, incluida su lista de comisiones, con las
mismas validaciones del alta. La lista enviada reemplaza a la anterior.

#### Scenario: Cambio del porcentaje de comisión

- **WHEN** el administrador abre un ramo, cambia el porcentaje de comisión de una aseguradora y guarda
- **THEN** el detalle del ramo devuelve el porcentaje nuevo

### Requirement: Inactivación en lugar de borrado

El sistema DEBE (MUST) permitir activar e inactivar un ramo. NO DEBE permitir eliminar un ramo con pólizas
asociadas; un ramo sin pólizas sí se puede eliminar.

#### Scenario: Ramo con pólizas asociadas

- **WHEN** el administrador intenta eliminar un ramo que tiene pólizas asociadas
- **THEN** el sistema responde `409` con el código `ramo_con_polizas` y un mensaje que indica cuántas pólizas tiene y que sólo se puede inactivar

#### Scenario: Ramo sin pólizas

- **WHEN** el administrador elimina un ramo sin pólizas asociadas
- **THEN** el ramo deja de aparecer en el listado

#### Scenario: Inactivar un ramo

- **WHEN** el administrador inactiva un ramo
- **THEN** el ramo pasa a la pestaña "Inactivos" y deja de aparecer en `GET /api/ramos?activo=true`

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

### Requirement: IVA aplicable a la prima

El ramo DEBE (MUST) guardar la marca "Aplica IVA a la prima", activa por defecto. Cuando está
inactiva, la liquidación de las pólizas del ramo DEBE usar IVA cero (HU-015 CA-2).

#### Scenario: Ramo sin IVA

- **WHEN** el administrador desactiva "Aplica IVA a la prima" y guarda el ramo
- **THEN** el detalle del ramo devuelve `aplica_iva = false`
- **AND** las liquidaciones nuevas de ese ramo tienen IVA cero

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
