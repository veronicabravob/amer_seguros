## ADDED Requirements

### Requirement: Nueva liquidación por anexo

Un anexo que modifica la prima neta o el valor asegurado DEBE (MUST) producir una liquidación nueva
con el mismo cálculo de la emisión y los porcentajes congelados en la póliza (IVA, gastos,
comisión de la agencia y retenciones). La liquidación anterior NO DEBE (MUST NOT) perderse: queda
consultable en el anexo. La comisión del vendedor congelada al emitir no cambia.

#### Scenario: Anexo que sube la prima neta

- **WHEN** se registra un anexo que cambia la prima neta de `$ 1.000.000` a `$ 1.200.000` en una póliza con IVA del 19 %
- **THEN** la póliza queda con prima neta `$ 1.200.000`, IVA `$ 228.000` y prima anual `$ 1.428.000`
- **AND** el anexo conserva la liquidación anterior con prima neta `$ 1.000.000`
