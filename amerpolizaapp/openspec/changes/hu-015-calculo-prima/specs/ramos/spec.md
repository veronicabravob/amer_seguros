## ADDED Requirements

### Requirement: IVA aplicable a la prima

El ramo DEBE (MUST) guardar la marca "Aplica IVA a la prima", activa por defecto. Cuando está
inactiva, la liquidación de las pólizas del ramo DEBE usar IVA cero (HU-015 CA-2).

#### Scenario: Ramo sin IVA

- **WHEN** el administrador desactiva "Aplica IVA a la prima" y guarda el ramo
- **THEN** el detalle del ramo devuelve `aplica_iva = false`
- **AND** las liquidaciones nuevas de ese ramo tienen IVA cero
