# comisiones Specification

## Purpose
Define la comisión del vendedor de cada póliza: cómo se calcula sobre la base de su esquema, cómo
se congela al emitir, cómo se muestra junto a la de la agencia y cómo se consulta por vendedor y
periodo. Sólo la ven los perfiles con `comisiones.ver`.

## Requirements

### Requirement: Comisión de agencia y de vendedor

Al consultar una póliza con vendedor asignado, el sistema DEBE (MUST) mostrar la comisión que paga
la aseguradora a la agencia y la parte que corresponde al vendedor, calculada sobre la base de su
esquema (prima neta, comisión de la agencia sin deducciones o con deducciones) con el porcentaje del
año de vigencia de la póliza. Sólo los perfiles con `comisiones.ver` DEBEN ver estos valores.

#### Scenario: Póliza con vendedor asignado

- **WHEN** la administradora abre una póliza cuyo vendedor cobra 30 % sobre la comisión de la agencia sin deducciones
- **THEN** la tarjeta "Comisión del vendedor" muestra la comisión de la agencia, la base y la comisión del vendedor igual al 30 % de la comisión de la agencia

### Requirement: Retenciones aplicadas

Cuando el vendedor tiene retención o ICA configurados, el valor a pagar DEBE (MUST) mostrar la
comisión bruta, cada retención (calculadas sobre la comisión bruta) y el neto, que nunca es
negativo. Si el vendedor es agencia, se suma el IVA de su comisión al total a pagar.

#### Scenario: Vendedor con retención e ICA

- **WHEN** el vendedor tiene 10 % de retención y 0,97 % de ICA y su comisión bruta es `$ 100.000`
- **THEN** se muestran la comisión bruta `$ 100.000`, la retención `$ 10.000`, el ICA `$ 970` y el neto `$ 89.030`

### Requirement: Póliza sin vendedor

Cuando la póliza no tiene vendedor asignado, la comisión del vendedor DEBE (MUST) ser cero y el
sistema DEBE indicarlo explícitamente.

#### Scenario: Comisión de vendedor en cero

- **WHEN** la administradora abre una póliza sin vendedor asignado
- **THEN** la tarjeta indica "Sin vendedor asignado" y la comisión del vendedor es `$ 0`

### Requirement: Consulta por vendedor y periodo

El administrador DEBE (MUST) poder consultar las comisiones de un vendedor en un rango de fechas y
obtener el listado de pólizas con su comisión y el total del periodo. El periodo se filtra por la
fecha de expedición de la póliza, con ambos extremos incluidos.

#### Scenario: Rango de fechas con total

- **WHEN** la administradora elige un vendedor y un rango de fechas en "Comisiones por vendedor"
- **THEN** ve las pólizas de ese vendedor expedidas en el rango, cada una con su comisión, y una fila de total igual a la suma

### Requirement: Congelado histórico

La comisión del vendedor DEBE (MUST) quedar guardada con la póliza al emitirla. Cambiar después el
esquema del vendedor NO DEBE alterar la comisión de las pólizas ya emitidas.

#### Scenario: Cambio del esquema después de emitir

- **WHEN** la administradora cambia el porcentaje del vendedor después de emitir una póliza suya
- **THEN** la póliza conserva la comisión con la que se emitió, en el detalle y en la consulta por periodo
