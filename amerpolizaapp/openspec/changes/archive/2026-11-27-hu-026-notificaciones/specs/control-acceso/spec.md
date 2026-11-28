## ADDED Requirements

### Requirement: Permisos de notificaciones al cliente

La matriz DEBE (MUST) incluir `notificaciones.enviar` (Administrador y Asesor comercial) para
enviar el aviso de vencimiento desde la selección de pólizas, y `notificaciones.procesar` (sólo
Administrador) para ejecutar el proceso diario desde el API. Cobros y Recepción NO DEBEN enviar
avisos.

#### Scenario: Cobros intenta enviar avisos

- **WHEN** un usuario de Cobros envía la acción masiva "Enviar aviso de vencimiento"
- **THEN** el backend responde `403 sin_permiso` y la interfaz no le muestra la acción
