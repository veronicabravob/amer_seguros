# liquidacion-polizas Specification

## Purpose
Define cómo se liquida una póliza en el backend: prima neta, IVA de la prima y de los gastos,
gastos de expedición, total a pagar, comisión de la agencia, retenciones de la aseguradora y
comisión neta, con aritmética decimal exacta, redondeo al peso y la liquidación congelada con la
póliza.

## Requirements

### Requirement: Descomposición de la prima

El sistema DEBE (MUST) calcular la liquidación en el backend con aritmética decimal exacta y
redondear cada valor al peso (0,5 sube) una sola vez. A partir de una prima total con IVA incluido
DEBE calcular la prima neta y el IVA de modo que prima neta + IVA = total; a partir de una prima
neta DEBE calcular el IVA y el total con la misma igualdad. El total a pagar DEBE ser prima neta +
gastos + IVA. `POST /api/polizas/liquidar` DEBE previsualizar la liquidación sin guardar nada y
sólo para quien puede crear pólizas.

#### Scenario: Prima total con IVA incluido

- **WHEN** se liquida una prima total de `$ 14.880.000` con IVA incluido al 19 %
- **THEN** la prima neta es `$ 12.504.202` y el IVA `$ 2.375.798`
- **AND** prima neta más IVA suma exactamente el total

#### Scenario: Prima neta capturada

- **WHEN** se liquida una prima neta de `$ 1.000.000` con IVA del 19 %
- **THEN** el IVA es `$ 190.000` y la prima anual `$ 1.190.000`

#### Scenario: Redondeo al peso

- **WHEN** un valor calculado termina exactamente en 0,5 pesos
- **THEN** se redondea al peso siguiente y la igualdad prima neta + IVA = total se conserva

### Requirement: Ramo sin IVA

Cuando el ramo tiene el IVA marcado como no aplicable, el sistema DEBE (MUST) liquidar con IVA
cero aunque la aseguradora tenga otro porcentaje o se envíe otro.

#### Scenario: IVA no aplicable

- **WHEN** se liquida una póliza de un ramo con IVA no aplicable
- **THEN** el IVA es cero y la prima neta es igual al total

### Requirement: Comisión según ramo y aseguradora

La comisión de la agencia DEBE (MUST) calcularse sobre la prima neta con el porcentaje que el
ramo define para la aseguradora de la póliza, salvo que un usuario con `comisiones.ver` lo ajuste.
Sin `comisiones.ver` el API NO DEBE entregar porcentajes ni valores de comisión ni de retenciones.

#### Scenario: Porcentaje del ramo para la aseguradora

- **WHEN** el ramo define un 20 % de comisión para la aseguradora y la prima neta es `$ 1.000.000`
- **THEN** la comisión es `$ 200.000` sobre la prima neta

#### Scenario: Usuario sin permiso de comisiones

- **WHEN** un asesor liquida una prima
- **THEN** la respuesta trae comisión, retenciones y comisión neta en `null`

### Requirement: Gastos de expedición con IVA

Los gastos de expedición DEBEN (MUST) proponerse desde el ramo y la aseguradora y sumarse al total
a pagar. Cuando el ramo tiene activo "Calcular IVA a gastos de expedición", el IVA de los gastos
DEBE sumarse al IVA y al total a pagar.

#### Scenario: Marca activa en el ramo

- **WHEN** se liquida una póliza de un ramo con "Calcular IVA a gastos de expedición" y gastos de `$ 45.000` al 19 %
- **THEN** el IVA de los gastos es `$ 8.550` y se suma al total a pagar

### Requirement: Retenciones de la aseguradora

Cuando la aseguradora tiene retención, retención de IVA o ICA configuradas, el sistema DEBE (MUST)
calcular la retención en la fuente y la ReteICA sobre la comisión bruta, y la ReteIVA sobre el IVA
de la comisión (comisión × % de IVA configurado en la aseguradora × % de ReteIVA), descontarlas y
mostrar la comisión neta, que nunca es negativa. La ReteIVA DEBE aplicarse sólo si la agencia es
responsable de IVA (`AGENCIA_RESPONSABLE_IVA`, por defecto sí); si no lo es, vale 0. La suma de
los porcentajes efectivos sobre la comisión NO DEBE superar 100.

#### Scenario: Retenciones combinadas

- **WHEN** la aseguradora tiene 19 % de IVA, 11 % de retención, 15 % de ReteIVA y 0,97 % de ICA y la comisión es `$ 200.000`
- **THEN** las retenciones son `$ 22.000`, `$ 5.700` (200.000 × 19 % × 15 %) y `$ 1.940`
- **AND** la comisión neta es `$ 170.360`

#### Scenario: Agencia no responsable de IVA

- **WHEN** la agencia no es responsable de IVA y se liquida la misma comisión de `$ 200.000`
- **THEN** la ReteIVA es `$ 0` y la comisión neta es `$ 176.060`

### Requirement: Formato de moneda

Todo valor monetario DEBE (MUST) presentarse en pesos colombianos con separador de miles y sin
decimales.

#### Scenario: Presentación de un valor

- **WHEN** se presenta la prima anual de una póliza de `$ 14.880.000`
- **THEN** se muestra como `$ 14.880.000`

### Requirement: Prima no válida

El sistema DEBE (MUST) rechazar una prima cero o negativa con `422` en el campo `prima` y el
mensaje "La prima debe ser mayor que cero".

#### Scenario: Prima cero o negativa

- **WHEN** se intenta liquidar una prima de `0` o de `-1000`
- **THEN** el sistema responde `422` con el campo `prima` y no calcula nada

### Requirement: Liquidación congelada

La liquidación DEBE (MUST) guardarse con la póliza, con los porcentajes y valores que se usaron.
Cambiar después la configuración del ramo o de la aseguradora NO DEBE cambiar la liquidación de
una póliza ya registrada.

#### Scenario: Cambio posterior del porcentaje del ramo

- **WHEN** después de registrar una póliza se cambia el porcentaje de comisión de su ramo
- **THEN** el detalle de la póliza sigue mostrando el porcentaje y la comisión con que se registró

### Requirement: Nueva liquidación por anexo

Un anexo con prima DEBE (MUST) liquidarse por sí mismo con el mismo cálculo de la emisión y los
porcentajes congelados en la póliza (IVA, comisión de la agencia y retenciones), sin gastos de
expedición; sus valores se guardan en el anexo (con signo en una devolución) y se suman a la
liquidación de la póliza, que queda como prima inicial más anexos. La liquidación anterior de la
póliza NO DEBE (MUST NOT) perderse: queda consultable en el anexo. La comisión del vendedor
congelada al emitir no cambia.

#### Scenario: Anexo que sube la prima neta

- **WHEN** se registra un anexo con prima neta `$ 200.000` en una póliza con prima neta `$ 1.000.000` e IVA del 19 %
- **THEN** el anexo queda con IVA `$ 38.000` y prima con IVA `$ 238.000`, y la póliza con prima neta `$ 1.200.000`, IVA `$ 228.000` y prima anual `$ 1.428.000`
- **AND** el anexo conserva la liquidación anterior de la póliza con prima neta `$ 1.000.000`
