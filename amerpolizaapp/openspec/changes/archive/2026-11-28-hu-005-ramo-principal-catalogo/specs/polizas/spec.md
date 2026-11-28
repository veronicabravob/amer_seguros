## MODIFIED Requirements

### Requirement: Beneficiario oneroso no aplicable

Si el ramo de la póliza exige o no beneficiario oneroso lo DEBE (MUST) decidir la marca "Admite
beneficiario oneroso" del ramo principal de ese ramo, configurable en Configuración (HU-005), y no
una lista fija en el código. Cuando el ramo de la póliza no exige beneficiario oneroso, el bloque
DEBE mostrar "No aplica" en lugar de datos vacíos.

#### Scenario: Ramo que no lo exige

- **WHEN** el asesor abre "Tomador y asegurado" de una póliza de un ramo que no exige beneficiario oneroso
- **THEN** el bloque del beneficiario muestra "No aplica"

#### Scenario: La marca del ramo principal cambia

- **WHEN** el administrador apaga "Admite beneficiario oneroso" en el ramo principal de una póliza que lo mostraba
- **THEN** el bloque del beneficiario de esa póliza muestra "No aplica"
