# acciones-masivas Specification

## Purpose
Define la selección múltiple de los listados de pólizas y clientes y la ejecución de acciones por
lote: conteo, selección de la página, aviso antes de perderla, confirmación, resultado parcial por
registro, permisos por acción y auditoría del lote.

## Requirements

### Requirement: Selección y conteo

Los listados de pólizas y de clientes DEBEN (MUST) permitir marcar registros con una casilla por
fila. Al haber al menos un registro marcado DEBE aparecer la barra de acciones con el número de
registros seleccionados, y el encabezado de la pantalla DEBE mostrar el mismo número.

#### Scenario: Marcado de tres filas

- **WHEN** el usuario marca tres filas del listado de pólizas
- **THEN** aparece la barra de acciones con "3 seleccionadas"
- **AND** el encabezado de la pantalla indica "3 seleccionadas"

### Requirement: Selección de todo lo filtrado

La casilla del encabezado DEBE (MUST) seleccionar todos los registros que el listado muestra con
el filtro actual en la página visible, y sólo esos (no los de otras páginas), indicando cuántos son.

#### Scenario: Casilla del encabezado

- **WHEN** el usuario aplica un filtro y marca la casilla del encabezado
- **THEN** quedan seleccionadas todas las filas visibles del filtro actual
- **AND** la barra indica cuántas son y que son todas las de esta página

### Requirement: Limpieza de la selección

La acción "Limpiar" de la barra DEBE (MUST) vaciar la selección y ocultar la barra.

#### Scenario: Acción "Limpiar"

- **WHEN** el usuario presiona "Limpiar" con registros seleccionados
- **THEN** ninguna fila queda marcada, la barra desaparece y el encabezado indica 0 seleccionadas

### Requirement: Confirmación de la acción masiva

Toda acción masiva con efectos sobre los registros DEBE (MUST) pedir confirmación antes de
ejecutarse, indicando la acción y cuántos registros se verán afectados. Cancelar no ejecuta nada.

#### Scenario: Ejecución de una acción sobre la selección

- **WHEN** el usuario elige una acción masiva con registros seleccionados
- **THEN** el sistema muestra una confirmación con el nombre de la acción y el número de registros afectados
- **AND** la acción sólo se envía al backend al confirmar

### Requirement: Resultado parcial

El backend DEBE (MUST) procesar el lote en una sola petición y devolver el resultado de cada
identificador; un registro que falla no impide procesar los demás. La interfaz DEBE informar
cuántos registros se procesaron y cuántos no, con el motivo de cada fallo.

#### Scenario: Fallo en algunos registros

- **WHEN** la acción falla para algunos registros del lote
- **THEN** los demás quedan procesados
- **AND** el sistema informa cuántos se procesaron, cuántos no y el motivo de cada uno que falló

### Requirement: La selección no navega

Marcar o desmarcar la casilla de una fila NO DEBE (MUST NOT) abrir el detalle del registro.

#### Scenario: Clic sobre la casilla de una fila

- **WHEN** el usuario hace clic en la casilla de una fila
- **THEN** la fila queda marcada y la pantalla sigue en el listado

### Requirement: Aviso antes de perder la selección

La selección DEBE (MUST) perderse al cambiar de filtro o de página, y el sistema DEBE avisar
antes de perderla, permitiendo conservarla. Cuando el cambio no puede detenerse (la búsqueda global
de la barra superior en pólizas), la selección se vacía y el sistema DEBE informarlo.

#### Scenario: Cambio de página con registros seleccionados

- **WHEN** el usuario tiene registros seleccionados y cambia de filtro o de página
- **THEN** el sistema avisa que se perderá la selección
- **AND** si conserva la selección no cambia nada, y si sigue se aplica el cambio con la selección vacía

### Requirement: Permisos de las acciones masivas

Cada acción masiva DEBE (MUST) declarar el permiso de la matriz que exige y el backend DEBE
validarlo: un perfil sin ese permiso recibe `403 sin_permiso` para el lote completo y el intento
queda auditado. La interfaz sólo DEBE ofrecer las acciones que el perfil puede ejecutar. Los
registros que el usuario no puede consultar fallan como no disponibles.

#### Scenario: Perfil sin el permiso de la acción

- **WHEN** un perfil sin el permiso de una acción masiva la envía al backend
- **THEN** el backend responde `403 sin_permiso` sin procesar ningún registro y registra la denegación

### Requirement: Auditoría por lote

Toda acción masiva DEBE (MUST) quedar auditada como un lote en la bitácora: usuario, acción,
módulo, identificadores, cuántos se procesaron y los fallidos con su motivo.

#### Scenario: Registro del lote

- **WHEN** termina una acción masiva
- **THEN** la bitácora tiene un evento de lote con el usuario, la acción, los identificadores y el resultado
