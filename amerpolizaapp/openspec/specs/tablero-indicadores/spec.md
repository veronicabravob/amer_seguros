# tablero-indicadores Specification

## Purpose
Define los indicadores del tablero (`/dashboard`): cómo se calculan sobre la cartera de cada
perfil, cómo se comparan con el cierre del mes anterior y cómo se presentan.

## Requirements

### Requirement: Indicadores calculados

El sistema DEBE (MUST) mostrar en `/dashboard` cuatro indicadores calculados en el backend sobre
la cartera del usuario, nunca valores fijos: pólizas activas (vigentes y por vencer), prima anual
en cartera (suma de la prima anual guardada de las pólizas activas, sin recalcularla), por vencer
en 30 días (pólizas vigentes cuyo fin cae entre hoy y 30 días, la misma regla del listado) y
renovaciones abiertas (pólizas renovables sin renovar que vencen en los próximos 30 días o
vencieron hace 30 días o menos). Los cuatro DEBEN calcularse en una sola consulta, contra la fecha
de hoy en la hora de Colombia.

#### Scenario: Apertura de /dashboard

- **WHEN** el usuario abre `/dashboard`
- **THEN** cada tarjeta muestra el valor calculado sobre las pólizas de su cartera
- **AND** al registrar una póliza vigente nueva, "Pólizas activas" aumenta en uno y la prima en cartera en su prima anual

#### Scenario: Reglas de cada indicador

- **WHEN** el sistema calcula los indicadores con pólizas vigentes, por vencer, vencidas, canceladas y renovadas
- **THEN** las canceladas y renovadas no cuentan, la que vence hoy cuenta como por vencer y una renovable vencida hace 31 días ya no es una renovación abierta

### Requirement: Comparación mensual

Cada indicador DEBE (MUST) compararse con su valor al cierre del mes anterior (último día del
mes), reconstruido por fechas: cuenta lo que ya estaba expedido, no está cancelado y no había sido
reemplazado por su renovación en esa fecha. La tarjeta DEBE mostrar la variación porcentual con un
decimal, su signo y su color: verde al alza, rojo a la baja.

#### Scenario: Existe información del mes anterior

- **WHEN** la cartera tenía pólizas activas al cierre del mes anterior
- **THEN** cada tarjeta muestra la variación porcentual con su signo y color ("▲ 100% vs mes anterior" en verde al alza, "▼" en rojo a la baja)

### Requirement: Sin historia suficiente

Cuando el valor del indicador al cierre del mes anterior es cero, el sistema NO DEBE (MUST NOT)
mostrar una variación: la tarjeta la omite en lugar de mostrar 0 %.

#### Scenario: No hay datos del mes anterior

- **WHEN** todas las pólizas de la cartera se expidieron este mes
- **THEN** las tarjetas muestran su valor sin variación porcentual

### Requirement: Alcance por rol

Los indicadores DEBEN (MUST) calcularse sobre las pólizas que el usuario puede consultar. El
asesor comercial DEBE ver sólo su cartera (pólizas donde es el asesor asignado); el administrador
ve la agencia completa.

#### Scenario: Asesor comercial frente a administrador

- **WHEN** un asesor comercial y la administradora abren el tablero
- **THEN** los indicadores del asesor consideran sólo sus pólizas
- **AND** los de la administradora incluyen también las pólizas de otros asesores

### Requirement: Formato de valores monetarios

Un indicador monetario DEBE (MUST) abreviarse en millones con un decimal como máximo (por ejemplo
`$4.812M`) y mostrar su valor exacto en pesos al pasar el cursor.

#### Scenario: Indicador en millones con valor exacto

- **WHEN** se muestra la prima anual en cartera
- **THEN** el valor aparece abreviado en millones y el valor exacto en pesos está disponible al pasar el cursor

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
