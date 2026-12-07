## MODIFIED Requirements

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
