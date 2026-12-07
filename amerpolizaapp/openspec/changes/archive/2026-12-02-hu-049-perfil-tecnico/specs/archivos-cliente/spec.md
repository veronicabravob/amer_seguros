## ADDED Requirements

### Requirement: Carga y eliminación de archivos del cliente sujetas a clientes.editar

Sólo quien puede editar clientes (`clientes.editar`: Administrador, Cobros y Técnico) DEBE (MUST)
poder cargar y eliminar sus archivos; el Asesor comercial sólo los consulta. La eliminación es
lógica: el archivo deja de listarse pero se conserva para auditoría, y queda en la actividad del
cliente. Para quien no tiene permiso las acciones no están disponibles y el API responde `403`.

#### Scenario: El asesor comercial intenta eliminar

- **WHEN** un asesor comercial abre la ficha del cliente e intenta eliminar un archivo por el API
- **THEN** la carga y la eliminación no aparecen en la ficha y el API responde `403`

#### Scenario: El Técnico elimina un archivo del cliente

- **WHEN** un usuario Técnico elimina un archivo de la ficha y confirma
- **THEN** el archivo deja de listarse, el contador baja y la actividad muestra "Eliminó el archivo"

## REMOVED Requirements

### Requirement: Eliminación de archivos del cliente sujeta a permiso

**Reason**: El perfil Recepción ya no existe y el asesor comercial dejó de editar clientes (HU-049).
**Migration**: Ver «Carga y eliminación de archivos del cliente sujetas a clientes.editar».
