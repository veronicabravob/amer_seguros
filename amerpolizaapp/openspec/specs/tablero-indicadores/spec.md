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
