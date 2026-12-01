## MODIFIED Requirements

### Requirement: Filtro por estado

Los chips Todas, Vigentes, Por vencer, Vencidas, Nuevas y Canceladas DEBEN (MUST) mostrar su
contador y filtrar el listado. «Canceladas» deja sólo las pólizas con estado Cancelada. El
encabezado DEBE indicar cuántas pólizas se muestran de cuántas hay, y el conteo DEBE corresponder al
total filtrado, no a la página.

#### Scenario: Chip "Por vencer"

- **WHEN** el asesor selecciona el chip "Por vencer"
- **THEN** la tabla muestra sólo pólizas cuyo vencimiento ocurre dentro de los próximos 30 días
- **AND** el encabezado indica cuántas de cuántas se muestran

#### Scenario: Chip "Canceladas"

- **WHEN** el asesor selecciona el chip "Canceladas"
- **THEN** la tabla muestra sólo pólizas canceladas, cada una con el estado «Cancelada», y el chip muestra cuántas hay
