## ADDED Requirements

### Requirement: Permiso para cancelar pólizas

La matriz DEBE (MUST) incluir `polizas.cancelar`, hoy sólo para el Administrador, para cancelar una
póliza en vigor de cualquier asesor. Sin la acción, el API DEBE responder `403 sin_permiso`
(auditado) y la interfaz NO DEBE mostrar «Cancelar póliza».

#### Scenario: Sólo el Administrador cancela

- **WHEN** un asesor comercial, un usuario de Cobros y uno de Recepción abren una póliza vigente
- **THEN** ninguno ve «Cancelar póliza» y el API les responde `403`, mientras el Administrador sí puede cancelarla
