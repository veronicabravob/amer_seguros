## ADDED Requirements

### Requirement: Permisos de comisiones por cobrar

La matriz DEBE (MUST) incluir `comisiones.cobrar` (sólo Administrador) para ver las comisiones por
cobrar a las aseguradoras, su detalle, el historial y los comprobantes de pagos de comisiones y
registrar pagos, y `comisiones.anular` (sólo Administrador) para anular un pago de comisiones. Todo
perfil con alguna de las dos DEBE tener `comisiones.ver` (HU-020 RN-2). Sin la acción, el API DEBE
responder `403 sin_permiso` (auditado) y la interfaz NO DEBE mostrar la pestaña Comisiones por
cobrar.

#### Scenario: Cobros y el asesor no ven las comisiones por cobrar

- **WHEN** un usuario de Cobros o un asesor comercial abre Cobros
- **THEN** no ve la pestaña Comisiones por cobrar, la ruta le responde «No tienes permiso» y el API le responde `403`
