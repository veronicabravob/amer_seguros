# busqueda-global Specification

## Purpose
Define la búsqueda de pólizas desde la barra superior: por número, cliente, documento y
aseguradora, sin distinguir mayúsculas ni acentos, combinada con los filtros del listado.

## Requirements

### Requirement: Búsqueda por número de póliza

El campo de búsqueda de la barra superior DEBE (MUST) filtrar el listado de pólizas por número de
póliza cuando el texto está contenido en el número. La búsqueda DEBE aplicarse con al menos 2
caracteres y tras 300 ms sin escribir.

#### Scenario: Texto parcial de número

- **WHEN** el usuario escribe "994-0024" en la búsqueda global estando en el listado de pólizas
- **THEN** el listado muestra únicamente las pólizas cuyo número contiene ese texto

### Requirement: Búsqueda por cliente o documento

La búsqueda DEBE (MUST) encontrar las pólizas cuyo tomador o asegurado tiene un nombre que contiene
el texto, o un documento que lo contiene comparando sólo letras y dígitos, y las pólizas cuya
aseguradora tiene un nombre que lo contiene.

#### Scenario: Texto parcial de nombre o documento

- **WHEN** el usuario escribe parte del nombre de un cliente o parte de su documento
- **THEN** el listado muestra las pólizas de ese cliente

### Requirement: Búsqueda sin resultados

Cuando ninguna póliza coincide, el listado DEBE (MUST) mostrar un estado vacío con el texto
buscado y una acción para limpiar la búsqueda.

#### Scenario: Estado vacío con acción de limpiar

- **WHEN** el usuario busca un texto que no coincide con ninguna póliza
- **THEN** el listado muestra el estado vacío con el texto buscado
- **AND** al usar "Limpiar búsqueda" el campo queda vacío y vuelve el listado completo

### Requirement: Normalización de mayúsculas y acentos

La búsqueda NO DEBE (MUST NOT) distinguir mayúsculas, minúsculas ni acentos.

#### Scenario: "andina", "ANDINA" y "Andina"

- **WHEN** el usuario busca "andina", luego "ANDINA" y luego "Ándina"
- **THEN** obtiene en los tres casos los mismos resultados que con la escritura exacta del nombre

### Requirement: Convivencia con los filtros

La búsqueda y los filtros del listado DEBEN (MUST) combinarse por intersección, nunca
sustituirse, y el contador del encabezado DEBE reflejar el total filtrado. El texto buscado DEBE
conservarse al cambiar entre vista tabla y tarjetas.

#### Scenario: Filtro de estado activo más texto de búsqueda

- **WHEN** hay un chip de estado activo y el usuario escribe en la búsqueda
- **THEN** el listado muestra sólo las pólizas que cumplen ambos criterios
- **AND** el contador del encabezado refleja ese total
