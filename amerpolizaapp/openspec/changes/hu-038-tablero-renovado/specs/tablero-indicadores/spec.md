## MODIFIED Requirements

### Requirement: Indicadores calculados

El sistema DEBE (MUST) mostrar en `/dashboard` una fila compacta de indicadores calculados en el
backend sobre la cartera del usuario, nunca valores fijos, contra la fecha de hoy en la hora de
Colombia:

- **Pólizas vigentes**: pólizas con `estado = Vigente` cuyo fin es hoy o posterior.
- **Primas emitidas del mes**: suma de la prima anual guardada de las pólizas expedidas desde el
  primer día del mes hasta hoy (nuevas y renovaciones; sin las canceladas), con su número de
  pólizas.
- **Comisiones del mes**: suma de la comisión guardada de esas mismas pólizas. Sólo para los
  perfiles con permiso de ver comisiones.
- **Cartera por cobrar**: saldo de las cuotas con saldo de las pólizas no canceladas, con el saldo
  vencido resaltado. Sólo para los perfiles con permiso de ver cobros.
- **Renovaciones en 30 días**: pólizas renovables con `estado = Vigente` cuyo fin cae entre hoy y
  30 días, con su prima anual, y cuántas renovables vencieron en los últimos 30 días sin renovarse.

Ningún valor DEBE recalcular la liquidación: se leen los valores guardados en cada póliza y cuota.

#### Scenario: Apertura de /dashboard

- **WHEN** el usuario abre `/dashboard`
- **THEN** cada tarjeta muestra el valor calculado sobre las pólizas de su cartera
- **AND** al registrar una póliza vigente expedida hoy, "Pólizas vigentes" aumenta en uno y "Primas emitidas del mes" en su prima anual

#### Scenario: Reglas de cada indicador

- **WHEN** el sistema calcula los indicadores con pólizas vigentes, por vencer, vencidas, canceladas y renovadas, y cuotas al día, vencidas y pagadas
- **THEN** las canceladas y renovadas no cuentan como vigentes, la cancelada no suma primas, la renovable que vence hoy cuenta en "Renovaciones en 30 días", la cuota pagada no suma cartera y la cuota vencida suma también al saldo vencido

#### Scenario: Indicadores según permisos

- **WHEN** un perfil sin permiso de ver comisiones o de ver cobros abre el tablero
- **THEN** no ve la tarjeta de comisiones o la de cartera por cobrar, y el API no le entrega esos valores

### Requirement: Comparación mensual

"Pólizas vigentes" DEBE (MUST) compararse con su valor al cierre del mes anterior (último día del
mes), reconstruido por fechas: cuenta lo que ya estaba expedido, no está cancelado y no había sido
reemplazado por su renovación en esa fecha. "Primas emitidas del mes" y "Comisiones del mes" DEBEN
compararse con el mismo periodo del mes anterior (del día 1 al mismo día, o al último día si el mes
anterior es más corto). La tarjeta DEBE mostrar la variación porcentual con un decimal, su signo y
su color: verde al alza, rojo a la baja. La cartera por cobrar y las renovaciones no llevan
variación.

#### Scenario: Existe información del mes anterior

- **WHEN** la cartera tenía pólizas vigentes al cierre del mes anterior y primas emitidas en el mismo periodo del mes anterior
- **THEN** cada tarjeta comparable muestra la variación porcentual con su signo y color ("▲ 100% vs mes anterior" en verde al alza, "▼" en rojo a la baja)

### Requirement: Formato de valores monetarios

Un indicador monetario DEBE (MUST) abreviarse en millones con un decimal como máximo (por ejemplo
`$4.812M`) y mostrar su valor exacto en pesos al pasar el cursor.

#### Scenario: Indicador en millones con valor exacto

- **WHEN** se muestran las primas emitidas del mes
- **THEN** el valor aparece abreviado en millones y el valor exacto en pesos está disponible al pasar el cursor

### Requirement: Alcance por rol

Todos los bloques del tablero DEBEN (MUST) calcularse sobre las pólizas que el usuario puede
consultar. El asesor comercial DEBE ver sólo su cartera (pólizas donde es el asesor asignado); el
administrador ve la agencia completa. Los bloques que comparan personas (por vendedor) sólo DEBEN
mostrarse a quien ve la agencia completa.

#### Scenario: Asesor comercial frente a administrador

- **WHEN** un asesor comercial y la administradora abren el tablero
- **THEN** los indicadores, la producción, las renovaciones, la cartera y la composición del asesor consideran sólo sus pólizas
- **AND** los de la administradora incluyen también las pólizas de otros asesores, y sólo ella ve la composición por vendedor

### Requirement: Accesibilidad del gráfico

Cada mes del gráfico de producción DEBE (MUST) exponer sus valores como texto accesible (mes,
primas y, si aplica, comisiones) y poder señalarse con el teclado.

#### Scenario: Lectura del valor de cada barra

- **WHEN** un lector de pantalla recorre el gráfico de producción
- **THEN** cada mes anuncia su nombre, sus primas emitidas y, para quien ve comisiones, sus comisiones

### Requirement: Sin historia suficiente

Cuando el valor de comparación (cierre del mes anterior o mismo periodo del mes anterior) es cero,
el sistema NO DEBE (MUST NOT) mostrar una variación: la tarjeta la omite en lugar de mostrar 0 %.

#### Scenario: No hay datos del mes anterior

- **WHEN** todas las pólizas de la cartera se expidieron este mes
- **THEN** las tarjetas muestran su valor sin variación porcentual

## ADDED Requirements

### Requirement: Producción de los últimos doce meses

El tablero DEBE (MUST) mostrar las primas emitidas por mes de los últimos doce meses, incluido el
actual, y, para quien ve comisiones, las comisiones del mismo mes sobre el mismo eje. Cada póliza
no cancelada cuenta en el mes de su expedición. Un mes sin producción DEBE aparecer en cero; las
alturas se calculan frente al mayor valor de la serie. Al señalar un mes, el tablero DEBE mostrar
sus primas, comisiones y número de pólizas; por omisión, el mes en curso.

#### Scenario: Apertura del tablero

- **WHEN** el usuario abre el tablero
- **THEN** el gráfico muestra doce meses con las primas emitidas de cada uno, el mes en curso resaltado y su lectura arriba del gráfico

#### Scenario: Mes con cero producción

- **WHEN** un mes de la serie no tuvo pólizas expedidas
- **THEN** su columna se muestra en cero y las demás conservan su proporción

### Requirement: Renovaciones próximas y resultado

El tablero DEBE (MUST) mostrar las pólizas renovables vigentes que vencen en los próximos 0–30,
31–60 y 61–90 días, con su número y su prima anual, y el resultado de los vencimientos de los
últimos 90 días (sin canceladas): renovadas, sin renovar (aún vigentes y renovables) y no
renovables, con el porcentaje renovado (omitido si no hubo vencimientos).

#### Scenario: Ventanas de renovación

- **WHEN** la cartera tiene pólizas renovables que vencen en 10, 45 y 80 días, y una no renovable que vence en 10 días
- **THEN** cada ventana cuenta una póliza con su prima y la no renovable no aparece en las ventanas

#### Scenario: Resultado de los últimos 90 días

- **WHEN** en los últimos 90 días vencieron una póliza renovada, una renovable sin renovar y una marcada como no renovable
- **THEN** el tablero muestra una de cada una y "33,3 % renovado"

### Requirement: Cartera por edades

Para quien ve cobros, el tablero DEBE (MUST) repartir el saldo de las cuotas por cobrar de la
cartera del usuario por días de mora: al día (sin vencer), 1–30, 31–60 y más de 60 días, con el
saldo y el número de cuotas de cada tramo, y llevar al listado Por cobrar.

#### Scenario: Cuotas en cada tramo

- **WHEN** hay cuotas con saldo que vencen mañana y que vencieron hace 10, 45 y 90 días
- **THEN** cada tramo muestra una cuota con su saldo y la suma de los tramos es la cartera por cobrar

### Requirement: Composición de la cartera vigente

El tablero DEBE (MUST) mostrar la prima de las pólizas vigentes agrupada por aseguradora y por ramo
principal y, para quien ve la agencia completa, por vendedor: los cinco grupos de mayor prima (los
empates, por nombre) y el resto sumado como "Otros", cada uno con su número de pólizas, su prima y
su participación en el total. La comisión de cada grupo sólo DEBE aparecer para quien ve
comisiones.

#### Scenario: Aseguradoras de mayor prima

- **WHEN** la cartera vigente tiene siete aseguradoras
- **THEN** la vista por aseguradora muestra las cinco de mayor prima en orden y "Otros" con las dos restantes, y las participaciones suman 100 %

### Requirement: Tablero sin datos

Con una cartera vacía el tablero DEBE (MUST) mostrar los indicadores en cero, sin variación, y en
cada bloque un mensaje que diga qué falta, nunca un gráfico vacío ni un error.

#### Scenario: Base de datos nueva

- **WHEN** un usuario sin pólizas en su cartera abre el tablero
- **THEN** ve los indicadores en cero y los mensajes "Aún no hay producción registrada", "Sin renovaciones en los próximos 90 días", "No hay saldo por cobrar" y "Sin pólizas vigentes"

### Requirement: Tablero compacto

El tablero DEBE (MUST) caber sin desplazamiento horizontal desde 390 px de ancho y, en pantallas
de 1920×1080, sin desplazamiento vertical; en 1366×768 el desplazamiento vertical NO DEBE superar
media pantalla. Ningún bloque DEBE crecer con el número de pólizas.

#### Scenario: Pantalla de portátil y teléfono

- **WHEN** el usuario abre el tablero a 1366×768, 1920×1080 y 390×844
- **THEN** no aparece barra de desplazamiento horizontal y a 1920×1080 todo el tablero se ve sin desplazarse

## REMOVED Requirements

### Requirement: Producción de los últimos seis meses

**Reason**: Reemplazado por "Producción de los últimos doce meses", que muestra primas y comisiones
en lugar del número de pólizas nuevas.
**Migration**: `GET /api/dashboard/resumen` → `produccion`.

### Requirement: Mes sin producción

**Reason**: Integrado en "Producción de los últimos doce meses" (escenario "Mes con cero
producción").
**Migration**: Ninguna.

### Requirement: Cartera por ramo ordenada

**Reason**: Reemplazado por "Composición de la cartera vigente", que agrupa también por aseguradora
y por vendedor y limita a cinco grupos más "Otros".
**Migration**: `GET /api/dashboard/resumen` → `composicion.ramos`.

### Requirement: Proporción de las barras

**Reason**: Las barras de la composición muestran la participación en el total, no la proporción
frente al mayor grupo.
**Migration**: Ninguna.

