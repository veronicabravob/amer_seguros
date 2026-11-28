# Catálogos simples

## Purpose
Mantiene los cuatro catálogos simples del sistema —coberturas, motivos de estado de póliza,
estados de siniestro y tipos de afiliación— con un mismo comportamiento: alta desde un modal,
edición, búsqueda, nombre único dentro de cada catálogo e inactivación en lugar de borrado cuando
un elemento ya se usa. Los motivos llevan las acciones en las que aplican y los estados de
siniestro un color.

## Requirements

### Requirement: Creación de un elemento del catálogo

El Administrador DEBE (MUST) poder crear un elemento en cualquiera de los cuatro catálogos desde el
modal de la pantalla. El elemento creado DEBE aparecer en el listado con la fecha de creación del
día y el modal DEBE cerrarse. Los demás roles PUEDEN consultar los catálogos pero NO DEBEN poder
crear, editar, inactivar ni eliminar elementos (`403`).

#### Scenario: Alta desde el modal con nombre válido

- **WHEN** el Administrador abre el modal de un catálogo, escribe un nombre nuevo y confirma
- **THEN** el sistema responde `201`
- **AND** el modal se cierra
- **AND** el elemento aparece en el listado con la fecha de creación del día

#### Scenario: Un rol distinto de Administrador no puede crear

- **WHEN** un Asesor comercial intenta crear un elemento en un catálogo
- **THEN** el sistema responde `403` y no crea nada

### Requirement: Nombre obligatorio y único

El nombre DEBE (MUST) ser obligatorio y único dentro de cada catálogo, ignorando mayúsculas,
acentos y espacios sobrantes. Ante un nombre vacío o repetido el sistema NO DEBE crear el elemento
y DEBE mostrar el mensaje de validación bajo el campo. El mismo nombre PUEDE existir en catálogos
distintos.

#### Scenario: Nombre vacío

- **WHEN** el Administrador confirma el modal con el nombre vacío o sólo con espacios
- **THEN** el sistema responde `422` con el campo `nombre` marcado
- **AND** la interfaz muestra el mensaje bajo el campo y no crea el elemento

#### Scenario: Nombre repetido en el mismo catálogo

- **WHEN** el Administrador confirma un nombre que ya existe en ese catálogo, escrito con otras mayúsculas o espacios
- **THEN** el sistema responde `409` con el campo `nombre` marcado
- **AND** la interfaz muestra el mensaje bajo el campo y no crea el elemento

#### Scenario: El mismo nombre en otro catálogo es válido

- **WHEN** el Administrador crea en un catálogo un elemento con el nombre de un elemento de otro catálogo
- **THEN** el sistema lo crea sin error

### Requirement: Edición e inactivación

El Administrador DEBE (MUST) poder corregir el nombre y los atributos propios de un elemento,
respetando la unicidad, y DEBE poder inactivarlo o reactivarlo. Un elemento inactivo DEBE seguir
en el listado de configuración marcado como inactivo y NO DEBE aparecer al consultar sólo los
activos.

#### Scenario: Renombrar un elemento

- **WHEN** el Administrador edita un elemento y cambia su nombre por uno libre
- **THEN** el listado muestra el nombre nuevo

#### Scenario: Inactivar un elemento

- **WHEN** el Administrador inactiva un elemento
- **THEN** el listado lo muestra marcado como inactivo
- **AND** la consulta de elementos activos ya no lo incluye

### Requirement: Inactivación en lugar de borrado cuando ya se usa

Un elemento usado por un registro operativo NO DEBE (MUST NOT) eliminarse: el sistema DEBE
rechazar el borrado e indicar que se inactive. Un elemento sin usos PUEDE eliminarse.

#### Scenario: Elemento en uso

- **WHEN** el Administrador intenta eliminar un elemento que usa algún registro operativo
- **THEN** el sistema responde `409` indicando que el elemento está en uso y debe inactivarse
- **AND** el elemento sigue en el catálogo

#### Scenario: Elemento sin usos

- **WHEN** el Administrador elimina un elemento que ningún registro usa
- **THEN** el sistema responde `204` y el elemento desaparece del listado

### Requirement: Búsqueda

El listado de cada catálogo DEBE (MUST) mostrar sólo los elementos cuyo nombre contiene el texto
escrito en el buscador, sin distinguir mayúsculas ni acentos.

#### Scenario: Texto sin distinguir mayúsculas ni acentos

- **WHEN** el usuario escribe en el buscador parte de un nombre en mayúsculas y sin acentos
- **THEN** el listado muestra el elemento cuyo nombre lo contiene
- **AND** oculta los que no lo contienen

### Requirement: Marcas del motivo de póliza

Cada motivo de estado de póliza DEBE (MUST) indicar en qué acciones aplica —Cancelación, No
renovación, Creación de anexo—, con al menos una. Al pedir los motivos de una acción el sistema
DEBE devolver sólo los que tienen esa marca.

#### Scenario: Motivo marcado como Cancelación

- **WHEN** el Administrador crea un motivo marcado sólo como "Cancelación"
- **THEN** el listado muestra la marca de Cancelación activa y las otras dos inactivas
- **AND** el motivo aparece entre los motivos de la acción de cancelar póliza
- **AND** no aparece entre los motivos de la acción de crear anexo

#### Scenario: Motivo sin ninguna marca

- **WHEN** el Administrador crea un motivo sin marcar ninguna acción
- **THEN** el sistema responde `422` y no crea el motivo

### Requirement: Color del estado de siniestro

Cada estado de siniestro DEBE (MUST) tener un color hexadecimal válido (`#RRGGBB`). El listado
DEBE mostrar la muestra de ese color y la etiqueta del estado con ese color.

#### Scenario: Estado creado con color

- **WHEN** el Administrador crea un estado de siniestro eligiendo un color de la paleta
- **THEN** el listado muestra la muestra de ese color
- **AND** la etiqueta del estado usa ese color

#### Scenario: Color inválido

- **WHEN** se intenta crear un estado de siniestro con un color que no es `#RRGGBB`
- **THEN** el sistema responde `422` con el campo `color` marcado y no crea el estado

### Requirement: Cancelación del modal

Cerrar el modal sin confirmar NO DEBE (MUST NOT) crear ni modificar nada.

#### Scenario: Cierre con "Cancelar"

- **WHEN** el Administrador escribe un nombre en el modal y lo cierra con "Cancelar"
- **THEN** no se crea ningún elemento y el listado queda igual
