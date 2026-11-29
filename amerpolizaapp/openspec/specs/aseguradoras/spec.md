# Aseguradoras

## Purpose
Mantiene el catálogo de aseguradoras con las que opera la agencia: su identificación (nombre y NIT),
sus datos de contacto y de pago, y los porcentajes tributarios que después consume la liquidación
de la póliza. Permite buscarlas, editarlas y activarlas o inactivarlas sin perder el histórico.

## Requirements

### Requirement: Registro de una aseguradora

El sistema DEBE (MUST) permitir a un usuario con rol Administrador registrar una aseguradora con nombre y
NIT, y opcionalmente email, teléfono, dirección, código de intermediario, cuenta bancaria, link de
pago y los porcentajes de IVA, retención, retención de IVA y retención de ICA. La aseguradora
recién creada DEBE quedar activa y DEBE aparecer en el listado con su conteo de ramos en cero.

El NIT DEBE aceptarse con o sin puntos y guion, DEBE guardarse siempre con el formato
`NNN.NNN.NNN-D` y su dígito de verificación DEBE ser el que corresponde según el algoritmo de la
DIAN.

#### Scenario: Alta con nombre y NIT válidos

- **WHEN** el administrador guarda el formulario con un nombre y un NIT válidos
- **THEN** el sistema responde `201` con la aseguradora en estado activa
- **AND** la aseguradora aparece en la pestaña "Activas" del listado con `0` ramos

#### Scenario: El NIT se guarda normalizado

- **WHEN** el administrador escribe el NIT sólo con dígitos (por ejemplo `9001234568`)
- **THEN** el sistema guarda y muestra el NIT como `900.123.456-8`

#### Scenario: NIT con dígito de verificación incorrecto

- **WHEN** el administrador guarda un NIT cuyo dígito de verificación no corresponde
- **THEN** el sistema rechaza el guardado con `422` y señala el campo NIT con "El dígito de verificación del NIT no es válido"

### Requirement: Unicidad del NIT

El sistema NO DEBE (MUST NOT) permitir dos aseguradoras con el mismo NIT, comparado ya normalizado (escribirlo
con o sin puntos no evita la duplicidad).

#### Scenario: NIT ya registrado en la agencia

- **WHEN** el administrador intenta guardar una aseguradora con un NIT que ya tiene otra aseguradora
- **THEN** el sistema responde `409` con el código `nit_duplicado`
- **AND** el formulario señala el campo NIT con "Ya existe una aseguradora con este NIT"

### Requirement: Campos obligatorios

El nombre y el NIT DEBEN (MUST) ser obligatorios. La interfaz NO DEBE enviar la petición mientras falte
alguno de los dos, y el API DEBE rechazarla igualmente si llega sin ellos.

#### Scenario: Guardado sin nombre o sin NIT

- **WHEN** el administrador intenta guardar el formulario sin nombre o sin NIT
- **THEN** la interfaz marca los campos obligatorios vacíos con "Este campo es obligatorio"
- **AND** no se envía ninguna petición al API

### Requirement: Rango de los porcentajes

Los porcentajes de IVA, retención, retención de IVA y retención de ICA DEBEN (MUST) ser decimales con a lo
sumo dos decimales y DEBEN estar entre 0 y 100, ambos incluidos.

#### Scenario: Porcentaje fuera de 0–100

- **WHEN** el administrador guarda un porcentaje menor que 0 o mayor que 100
- **THEN** el sistema rechaza el guardado con `422`
- **AND** el campo del porcentaje muestra "El porcentaje debe estar entre 0 y 100"

### Requirement: Búsqueda en el listado

El listado DEBE (MUST) poder filtrarse por texto contenido en el nombre o en el NIT, sin distinguir
mayúsculas y aceptando el NIT con o sin puntos. Las aseguradoras DEBEN separarse en las pestañas
"Activas" e "Inactivas", cada una con su conteo.

#### Scenario: Texto parcial de nombre o NIT

- **WHEN** el usuario escribe parte del nombre o del NIT en el buscador del listado
- **THEN** la tabla muestra sólo las aseguradoras cuyo nombre o NIT contiene ese texto

#### Scenario: Pestañas de activas e inactivas

- **WHEN** el usuario abre la pestaña "Inactivas"
- **THEN** la tabla muestra sólo las aseguradoras inactivas y cada pestaña indica cuántas hay

### Requirement: Edición de una aseguradora

El sistema DEBE (MUST) permitir al administrador consultar y modificar los datos de una aseguradora
existente, aplicando las mismas validaciones que en el alta.

#### Scenario: Edición de datos de contacto

- **WHEN** el administrador abre una aseguradora desde el listado, cambia su teléfono y guarda
- **THEN** el listado muestra el teléfono nuevo

### Requirement: Inactivación protegida

El sistema DEBE (MUST) permitir activar e inactivar una aseguradora, y NO DEBE permitir inactivar una que
tenga pólizas vigentes. Una aseguradora inactiva NO DEBE ofrecerse en los selectores de creación de
póliza (`GET /api/aseguradoras?activa=true`), pero DEBE seguir consultable.

#### Scenario: Aseguradora con pólizas vigentes

- **WHEN** el administrador intenta inactivar una aseguradora que tiene pólizas vigentes
- **THEN** el sistema responde `409` con el código `aseguradora_con_polizas_vigentes`
- **AND** el mensaje informa cuántas pólizas vigentes la referencian

#### Scenario: Aseguradora sin pólizas vigentes

- **WHEN** el administrador inactiva una aseguradora sin pólizas vigentes
- **THEN** la aseguradora pasa a la pestaña "Inactivas"
- **AND** deja de aparecer en `GET /api/aseguradoras?activa=true`

### Requirement: Sólo el administrador modifica el catálogo

Consultar aseguradoras DEBE (MUST) requerir sesión. Crear, editar y cambiar el estado DEBEN requerir el
rol Administrador.

#### Scenario: Usuario sin rol administrador intenta crear

- **WHEN** un usuario con sesión y rol distinto de Administrador envía `POST /api/aseguradoras`
- **THEN** el sistema responde `403` con el código `sin_permiso` y no crea la aseguradora

### Requirement: Opción de girar neto de comisión

El formulario de la aseguradora DEBE (MUST) permitir marcar «Gira neto de comisión» (por omisión
desmarcado) cuando la aseguradora deja que AMER descuente su comisión al girarle las primas
(HU-035). El valor se guarda con la aseguradora, la edición queda en la bitácora y una edición que
no envía la opción NO DEBE cambiarla.

#### Scenario: Marcar una aseguradora para girar neto

- **WHEN** la administradora activa «Gira neto de comisión» en una aseguradora y guarda
- **THEN** al volver a abrirla la opción sigue activa y Por pagar a aseguradoras la muestra como «Gira neto»
