## ADDED Requirements

### Requirement: Cadena de renovaciones en el detalle

El detalle de una póliza DEBE (MUST) mostrar de qué póliza es renovación y por cuál fue renovada,
con enlaces, para consultar la cadena de vigencias (HU-016 RN-2).

#### Scenario: Póliza renovada y su renovación

- **WHEN** el usuario abre una póliza renovada y luego su renovación
- **THEN** la primera muestra "Renovada por" con el número de la segunda y la segunda "Renovación de" con el número de la primera
