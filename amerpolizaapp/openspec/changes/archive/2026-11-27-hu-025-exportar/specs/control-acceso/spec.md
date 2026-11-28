## MODIFIED Requirements

### Requirement: Comisiones sólo para el Administrador

Los valores de comisión DEBEN (MUST) ser visibles sólo para perfiles con `comisiones.ver`
(Administrador). Para los demás, el API NO DEBE entregarlos y la interfaz DEBE ocultar sus
campos, no mostrarlos vacíos. Las exportaciones de listados (HU-025) DEBEN aplicar la misma regla:
sin `comisiones.ver` el archivo no trae columnas de comisión, y las columnas se deciden en el
backend.

#### Scenario: El administrador ve las comisiones

- **WHEN** el Administrador consulta `GET /api/ramos` o el detalle de una póliza
- **THEN** cada comisión trae su porcentaje y sus gastos
- **AND** el detalle de la póliza muestra la fila de comisión

#### Scenario: Exportación sin permiso sobre comisiones

- **WHEN** un perfil sin `comisiones.ver` exporta el listado de pólizas
- **THEN** el archivo no incluye las columnas "% comisión" ni "Comisión"
