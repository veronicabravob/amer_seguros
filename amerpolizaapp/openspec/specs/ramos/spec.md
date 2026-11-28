# Ramos

## Purpose
Define los ramos y subramos con los que trabaja la agencia, cada uno con la comisión que paga cada
aseguradora asociada y con las marcas que afectan la liquidación de la póliza (IVA sobre gastos de
expedición) y la prospección (mapa de oportunidad). Es la configuración que después consume el
cálculo de la póliza.

## Requirements

### Requirement: Registro de ramo con subramo

El sistema DEBE (MUST) permitir a un usuario con rol Administrador registrar un ramo eligiendo un ramo
principal de la lista de líneas de negocio (Autos/Vehículos, Cumplimiento, Responsabilidad Civil,
Vida, Salud, Transporte, Todo Riesgo, Manejo) y escribiendo un subramo. El ramo nuevo DEBE quedar
activo y aparecer en el listado con su fecha de creación. Un ramo principal fuera de esa lista DEBE
rechazarse.

#### Scenario: Alta con ramo principal y subramo

- **WHEN** el administrador selecciona un ramo principal, escribe un subramo y guarda
- **THEN** el sistema responde `201` con el ramo activo
- **AND** el ramo aparece en el listado con la fecha de creación del día

#### Scenario: Ramo principal fuera de la lista

- **WHEN** se envía `POST /api/ramos` con un ramo principal que no está en la lista
- **THEN** el sistema responde `422` señalando el campo `ramo_principal`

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

Consultar ramos DEBE (MUST) requerir sesión. Crear, editar, cambiar el estado y eliminar DEBEN requerir el
rol Administrador.

#### Scenario: Usuario sin rol administrador intenta crear un ramo

- **WHEN** un usuario con sesión y rol distinto de Administrador envía `POST /api/ramos`
- **THEN** el sistema responde `403` con el código `sin_permiso` y no crea el ramo

### Requirement: IVA aplicable a la prima

El ramo DEBE (MUST) guardar la marca "Aplica IVA a la prima", activa por defecto. Cuando está
inactiva, la liquidación de las pólizas del ramo DEBE usar IVA cero (HU-015 CA-2).

#### Scenario: Ramo sin IVA

- **WHEN** el administrador desactiva "Aplica IVA a la prima" y guarda el ramo
- **THEN** el detalle del ramo devuelve `aplica_iva = false`
- **AND** las liquidaciones nuevas de ese ramo tienen IVA cero
