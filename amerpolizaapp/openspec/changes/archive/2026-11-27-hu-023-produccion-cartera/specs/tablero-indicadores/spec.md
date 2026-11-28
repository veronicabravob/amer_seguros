## ADDED Requirements

### Requirement: Producción de los últimos seis meses

El tablero DEBE (MUST) mostrar la producción mensual de los últimos seis meses, incluido el actual,
calculada en el backend sobre la cartera del usuario: cada póliza cuenta en el mes de su fecha de
expedición. El gráfico DEBE dibujar las pólizas nuevas (las que no son renovación) de cada mes,
resaltar el mes en curso y mostrar sobre el gráfico las pólizas nuevas del mes con su variación
frente al mes anterior (omitida si el mes anterior no tuvo pólizas nuevas).

#### Scenario: Apertura del tablero

- **WHEN** el usuario abre el tablero
- **THEN** el gráfico muestra seis columnas, una por cada uno de los últimos seis meses, con las pólizas nuevas de cada uno
- **AND** la columna del mes en curso aparece resaltada y su valor coincide con "pólizas nuevas este mes"

### Requirement: Mes sin producción

Un mes sin pólizas nuevas DEBE (MUST) aparecer en la serie con valor cero, sin romper la escala:
las alturas se calculan frente al mes de mayor producción y, si ningún mes tuvo producción, todas
las columnas quedan en cero.

#### Scenario: Mes con cero pólizas nuevas

- **WHEN** un mes de la serie no tuvo pólizas nuevas
- **THEN** su columna se muestra en cero y las demás conservan su proporción

### Requirement: Accesibilidad del gráfico

Cada barra del gráfico DEBE (MUST) exponer su valor como texto accesible para lectores de
pantalla (mes y número de pólizas nuevas).

#### Scenario: Lectura del valor de cada barra

- **WHEN** un lector de pantalla recorre el gráfico de producción
- **THEN** cada barra anuncia su mes y su número de pólizas nuevas

### Requirement: Cartera por ramo ordenada

El tablero DEBE (MUST) mostrar la cartera por ramo principal sumando sólo las pólizas vigentes
(vigentes y por vencer), con su número de pólizas y la prima anual guardada formateada en pesos,
ordenada de mayor a menor prima (los empates, por nombre). La comisión acumulada sólo DEBE
aparecer para los perfiles con permiso de ver comisiones.

#### Scenario: Ramos con prima acumulada

- **WHEN** se muestra la cartera por ramo
- **THEN** los ramos aparecen de mayor a menor prima acumulada, cada uno con su número de pólizas y el valor en pesos
- **AND** sólo la administradora ve la comisión acumulada de cada ramo

### Requirement: Proporción de las barras

La barra del ramo con mayor prima DEBE (MUST) ocupar el 100 % y las demás dibujarse en proporción
a ella.

#### Scenario: Ramo con la mayor prima

- **WHEN** un ramo concentra la mayor prima
- **THEN** su barra ocupa el 100 % y las demás se dibujan en proporción a ella
