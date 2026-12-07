## MODIFIED Requirements

### Requirement: Campos según el tipo de póliza

El asistente DEBE (MUST) mostrar los campos propios del tipo: "Tipo de colectivo" (Empleados,
Deudores, Estudiantes, Asociados o Empresarial) y "Número de asegurados" para Colectiva; "Criterio
de agrupación" y "Nº de pólizas a agrupar" para Agrupadora; "Riesgo" para Individual. Los
obligatorios de cada tipo DEBEN exigirse también en el backend. En la Colectiva con riesgos (o de
un ramo de vehículos) el número de asegurados NO DEBE escribirse: DEBE ser la cantidad de riesgos.

#### Scenario: Individual, Colectiva y Agrupadora

- **WHEN** el asesor selecciona el tipo "Colectiva", luego "Agrupadora" y luego "Individual"
- **THEN** con Colectiva aparecen "Tipo de colectivo" y "Número de asegurados", con Agrupadora "Criterio de agrupación" y "Nº de pólizas a agrupar", y con Individual el campo "Riesgo"

#### Scenario: Tipo de colectivo Empresarial

- **WHEN** el asesor elige Colectiva y el tipo de colectivo "Empresarial"
- **THEN** el asistente lo acepta y la póliza emitida queda con el tipo de colectivo "Empresarial"
