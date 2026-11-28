## MODIFIED Requirements

### Requirement: Alcance del perfil Asesor comercial

El Asesor comercial DEBE (MUST) ver Inicio, Clientes y Pólizas, crear clientes y pólizas, editar
sólo las pólizas donde figura como asesor y consultar la bitácora de cobro en modo lectura (HU-029
CA-4), sin registrar gestiones ni pagos. NO DEBE ver Configuración ni los valores de comisión.

#### Scenario: Asesor sin Configuración y con edición limitada a sus pólizas

- **WHEN** un asesor comercial inicia sesión
- **THEN** el menú muestra Inicio, Clientes y Pólizas, y no Configuración
- **AND** ve el botón "Crear póliza"
- **AND** la verificación de `polizas.editar` le permite una póliza donde es el asesor y le niega una de otro asesor
- **AND** `acciones` incluye `cobros.ver` y no `cobros.registrar`
