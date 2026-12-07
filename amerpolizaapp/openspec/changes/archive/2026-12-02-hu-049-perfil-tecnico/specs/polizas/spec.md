## MODIFIED Requirements

### Requirement: Edición limitada a las pólizas propias

Las acciones Editar y Renovar DEBEN (MUST) aparecer sólo cuando el usuario puede editar esa póliza:
el Administrador, Cobros y el Técnico cualquiera (HU-049), y el Asesor comercial ninguna. El backend
DEBE verificarlo con la matriz de permisos; el alcance «Propias» (sólo las pólizas donde figura como
asesor asignado) sigue disponible en la matriz para un perfil que lo tenga.

#### Scenario: Asesor con una póliza propia y una ajena

- **WHEN** un asesor abre una póliza donde es el asesor asignado y otra de otro asesor
- **THEN** no ve "Editar" ni "Renovar" en ninguna
- **AND** un usuario Técnico sí los ve en ambas
