## MODIFIED Requirements

### Requirement: Emisión de la póliza

Al confirmar en el paso 4, el sistema DEBE (MUST) crear la póliza en estado Vigente con la
liquidación calculada, asignada al **vendedor activo** elegido (HU-017: quien tiene `polizas.editar`
con alcance «Todas» —Administrador, Cobros y Técnico— puede elegir cualquier vendedor activo; un
perfil con alcance «Propias» sólo el vendedor enlazado a su cuenta), registrar el evento y, si
queda en vigor, convertir al Prospecto en Cliente. La cuenta dueña de la póliza es la enlazada al
vendedor o, si no tiene, quien emite. La póliza DEBE aparecer en el listado con la etiqueta NUEVA y
el asistente DEBE navegar a `/polizas`.

#### Scenario: Confirmación en el paso 4

- **WHEN** el asesor confirma en el paso 4
- **THEN** la póliza se crea en estado Vigente, aparece en el listado con la etiqueta NUEVA y el sistema navega a `/polizas`

#### Scenario: El Técnico elige cualquier vendedor

- **WHEN** un usuario Técnico sin vendedor enlazado llega al paso 4 del asistente
- **THEN** el selector le ofrece todos los vendedores activos
