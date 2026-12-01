## ADDED Requirements

### Requirement: Observaciones de la póliza

El detalle de la póliza DEBE (MUST) mostrar sus observaciones (o «Sin observaciones») y quien
puede editar la póliza DEBE poder cambiarlas después; texto libre de hasta 2000 caracteres. Cada
cambio DEBE quedar en el historial como una edición con el texto anterior y el nuevo. Quien no
puede editar la póliza NO DEBE ver la acción y el API DEBE responder `403`.

#### Scenario: Editar las observaciones

- **WHEN** el asesor dueño de la póliza edita sus observaciones y guarda
- **THEN** el detalle muestra el texto nuevo y el historial registra la edición con el texto anterior y el nuevo

#### Scenario: Sin permiso de edición

- **WHEN** un usuario que no puede editar la póliza intenta cambiar sus observaciones por el API
- **THEN** la acción no aparece en el detalle y el API responde `403`
