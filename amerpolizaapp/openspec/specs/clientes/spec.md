# Clientes

## Purpose
Gestiona los clientes de la agencia (personas, empresas y consorcios): su listado con búsqueda,
filtros combinables y paginación del lado del servidor, su alta, su ficha y su edición con el
ciclo de estados y la trazabilidad de los cambios.

## Requirements

### Requirement: Listado inicial de clientes

El sistema DEBE (MUST) mostrar en `/clientes` la tabla de clientes de la agencia, paginada del
lado del servidor con 25 registros por página, ordenada del más reciente al más antiguo, con el
conteo de resultados y el total de la agencia en el encabezado. Cada fila DEBE mostrar nombre,
tipo, documento con su tipo, teléfono y correo, ciudad, número de pólizas y estado. El conteo de
pólizas DEBE calcularse desde las pólizas asociadas, sin una consulta por fila. Cualquier usuario
con sesión DEBE poder consultar el listado.

#### Scenario: Apertura de /clientes

- **WHEN** el asesor abre `/clientes`
- **THEN** ve la tabla con los clientes de su agencia y la primera página de resultados
- **AND** el encabezado muestra el conteo de resultados y el total de clientes de la agencia

#### Scenario: Paginación del lado del servidor

- **WHEN** la consulta tiene más de 25 resultados
- **THEN** el API devuelve sólo los 25 de la página pedida junto con el total y el número de páginas
- **AND** la pantalla permite pasar a la página siguiente

### Requirement: Filtro por estado

El sistema DEBE (MUST) ofrecer los chips Todos, Clientes, Prospectos e Inactivos, cada uno con su
contador. Los contadores DEBEN reflejar la búsqueda, el tipo y la ciudad aplicados, pero no el
estado elegido. Al elegir un chip, la tabla y el conteo del encabezado DEBEN actualizarse.

#### Scenario: Chip "Prospectos"

- **WHEN** el asesor selecciona el chip "Prospectos"
- **THEN** la tabla muestra sólo clientes en estado Prospecto
- **AND** el conteo del encabezado se actualiza al número de prospectos

### Requirement: Búsqueda por nombre, documento o correo

El sistema DEBE (MUST) filtrar los clientes cuyo nombre, documento o correo contengan el texto
buscado, sin distinguir mayúsculas ni acentos. En el documento DEBEN ignorarse los puntos y el
guion.

#### Scenario: Texto parcial sin distinguir mayúsculas

- **WHEN** el asesor escribe en el buscador una parte del nombre en otras mayúsculas o sin tilde
- **THEN** la tabla muestra sólo los clientes cuyo nombre, documento o correo contienen ese texto

#### Scenario: Búsqueda por documento sin puntos

- **WHEN** el asesor busca los dígitos de un documento sin los puntos
- **THEN** la tabla muestra el cliente con ese documento

### Requirement: Combinación de filtros

Los filtros de estado, búsqueda, tipo y ciudad DEBEN (MUST) combinarse: la tabla muestra sólo los
clientes que cumplen todas las condiciones aplicadas.

#### Scenario: Chip "Clientes" más ciudad "Duitama"

- **WHEN** el asesor aplica el chip "Clientes" y además filtra por ciudad "Duitama"
- **THEN** la tabla muestra únicamente los clientes en estado Cliente de Duitama

### Requirement: Resultado vacío

Cuando ningún cliente cumpla los criterios, el sistema DEBE (MUST) mostrar un estado vacío con la
acción "Limpiar filtros", que restablece la búsqueda, el chip, el tipo y la ciudad.

#### Scenario: Ningún cliente cumple los criterios

- **WHEN** ningún cliente cumple los criterios aplicados
- **THEN** la tabla muestra el estado vacío con la acción "Limpiar filtros"
- **AND** al usarla vuelve a mostrarse el listado completo

### Requirement: Apertura del detalle

El sistema DEBE (MUST) navegar a `/clientes/{id}` al hacer clic en una fila o en su botón de ver.

#### Scenario: Clic en la fila o en el botón de ver

- **WHEN** el asesor hace clic en una fila o en el botón de ver
- **THEN** el sistema navega a `/clientes/{id}` del cliente elegido

### Requirement: Distintivo por tipo

Cada fila DEBE (MUST) mostrar la etiqueta de su tipo (PERSONA, EMPRESA o CONSORCIO) y un avatar
con las iniciales del nombre, con el color del tipo. Un cliente Inactivo DEBE verse atenuado y NO
DEBE ofrecerse como cliente seleccionable para nuevas pólizas.

#### Scenario: Persona, Empresa y Consorcio con su etiqueta y avatar

- **WHEN** el listado incluye una persona, una empresa y un consorcio
- **THEN** cada fila muestra la etiqueta de tipo correspondiente
- **AND** el avatar muestra las iniciales del nombre

#### Scenario: Cliente inactivo atenuado y no seleccionable

- **WHEN** el listado incluye un cliente Inactivo
- **THEN** su fila se muestra atenuada
- **AND** el cliente no aparece entre los clientes seleccionables para nuevas pólizas
