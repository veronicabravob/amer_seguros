# historial-poliza Specification

## Purpose
Define el historial completo e inalterable de una póliza: todos sus eventos y los de su cadena de renovaciones, en orden cronológico inverso, con tipo, autor y fecha.

## Requirements

### Requirement: Historial completo

La pestaña "Historial" DEBE (MUST) mostrar, en orden cronológico inverso, todo lo que le ha pasado a
la póliza: creación, anexos, renovaciones (incluida la cadena de origen y renovaciones), cambios de
estado, cargas y eliminaciones de archivos, gestiones de cobro, pagos y siniestros, cada uno con su
tipo, autor y fecha y, cuando aplica, los valores antes y después.

#### Scenario: Pestaña Historial con todos los tipos de evento

- **WHEN** el usuario abre la pestaña Historial de una póliza renovada que tiene un anexo, un archivo cargado, una gestión de cobro y un siniestro
- **THEN** ve esos eventos y la creación y la renovación, del más reciente al más antiguo, cada uno con su tipo, autor y fecha

### Requirement: Historial inalterable

El historial DEBE (MUST) ser de sólo escritura por el sistema: ningún usuario puede editar ni borrar
sus registros desde la interfaz ni desde el API.

#### Scenario: Consulta del historial por cualquier usuario

- **WHEN** cualquier usuario consulta el historial de una póliza
- **THEN** no hay acciones de editar ni borrar en la pestaña y el API rechaza modificar o borrar el historial
