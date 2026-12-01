# Filtros múltiples

## Purpose
Que todos los filtros de la aplicación (tablero, pólizas, clientes, cobros, usuarios y las
exportaciones) funcionen igual: varios valores a la vez, búsqueda, exclusión, chips de varios
estados, «Limpiar filtros», estado en la URL y una única convención de parámetros en el API
(HU-047).

## Requirements

### Requirement: Filtro de selección múltiple común

Toda pantalla que filtra un listado o un tablero por un catálogo (aseguradora, ramo, vendedor,
sede, tipo, ciudad, perfil) DEBE (MUST) usar el mismo componente de selección múltiple: un botón
con el resumen de lo elegido («Todos los ramos», el nombre si es uno, «3 ramos», «Todos menos X» o
«Todos menos 2») que abre un panel con búsqueda sin tildes ni mayúsculas, una casilla por opción,
«Seleccionar todo» y «Ninguno» sobre lo que muestra la búsqueda, modo Incluir / Excluir y
«Limpiar». Lo marcado DEBE aplicarse al cerrar el panel. El panel DEBE poder usarse sólo con el
teclado (flechas, Espacio, Enter, Esc) sin que Tab salga de él mientras está abierto, y exponer
una lista de selección múltiple accesible.

#### Scenario: Elegir varias aseguradoras

- **WHEN** en Por cobrar se abren las aseguradoras, se marcan dos y se aplica
- **THEN** el botón dice «2 aseguradoras» y el listado sólo trae cuotas de esas dos

#### Scenario: Buscar sin tildes

- **WHEN** se escribe «duitama» sin mayúsculas en la búsqueda del filtro de ciudad de clientes
- **THEN** aparece «Duitama» y «Seleccionar todo» marca sólo las ciudades que muestra la búsqueda

#### Scenario: Excluir

- **WHEN** se pasa el filtro de aseguradora a Excluir, se marca una y se aplica
- **THEN** el botón dice «Todas menos <aseguradora>» y el listado trae todas las demás

#### Scenario: Teclado

- **WHEN** con el foco en el botón se pulsa flecha abajo, se baja a la lista, se marca con Espacio y se pulsa Esc
- **THEN** el filtro se aplica y el foco vuelve al botón

### Requirement: Chips de estado de varios a la vez

Los chips de estado DEBEN (MUST) permitir varios encendidos a la vez con un patrón único: «Todos»
deja sin filtro de estado; cualquier otro chip se suma o se quita; sin ninguno encendido vuelve a
«Todos». El conteo de cada chip sigue calculándose con los demás filtros y el total del listado
no cuenta dos veces una fila que cumple dos chips.

#### Scenario: Dos estados a la vez

- **WHEN** en Por cobrar se encienden «Vencidas» y «Pendientes»
- **THEN** el listado trae las cuotas de los dos estados y los dos chips quedan encendidos

### Requirement: Limpiar filtros y filtros activos

Cada pantalla con filtros DEBE (MUST) mostrar cuántos filtros hay activos y un botón «Limpiar
filtros» que los quita todos, sólo cuando hay alguno activo.

#### Scenario: Limpiar

- **WHEN** hay una aseguradora y un estado elegidos y se pulsa «Limpiar filtros»
- **THEN** los filtros vuelven a «Todos» y el botón desaparece

### Requirement: Filtros en la URL

Los filtros DEBEN (MUST) vivir en la URL con el mismo formato en todas las pantallas: la clave
repetida para varios valores (`?ramo=1&ramo=2`), la clave con `_excluir` para excluir
(`?ramo_excluir=3`) y nada para «Todos», de modo que sobreviven a recargar y se pueden compartir.

#### Scenario: Recargar

- **WHEN** se recarga la página con dos aseguradoras elegidas
- **THEN** el listado y el botón siguen con las dos aseguradoras

### Requirement: Convención de parámetros del API

Los endpoints de listado, tablero y exportación DEBEN (MUST) aceptar en cada filtro varios
valores por clave repetida o separados por comas (salvo los de texto libre), la clave con
`_excluir` para excluir y un único valor como antes. DEBEN rechazar con 422 ids no enteros o no
positivos, valores fuera del conjunto permitido y más de 100 valores por parámetro, y aplicar los
filtros con `__in` / `exclude` sobre columnas indexadas. Las exportaciones DEBEN aplicar los
mismos filtros que el listado. Los filtros NO DEBEN ampliar lo que el perfil puede ver.

#### Scenario: Compatibilidad con un valor

- **WHEN** se pide `GET /api/polizas?ramo=5`
- **THEN** la respuesta es la misma que antes de HU-047

#### Scenario: Demasiados valores

- **WHEN** se piden 101 aseguradoras en un filtro
- **THEN** la respuesta es 422

#### Scenario: Exportar lo filtrado

- **WHEN** se exporta el listado de pólizas filtrado por dos ramos y excluyendo una aseguradora
- **THEN** el archivo trae exactamente las pólizas del listado

### Requirement: Filtros del tablero

El tablero DEBE (MUST) poder filtrarse por aseguradora, ramo y, con alcance de agencia, vendedor,
con el mismo componente; todos los bloques se calculan sobre la cartera filtrada, dentro de lo
que el perfil ya ve. Las opciones se cargan una vez y se reutilizan.

#### Scenario: Tablero de una aseguradora

- **WHEN** se elige una aseguradora en el tablero
- **THEN** indicadores, producción, renovaciones, cartera, composición y «Para hoy» sólo cuentan sus pólizas
