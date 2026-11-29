## ADDED Requirements

### Requirement: Permisos de giros a aseguradoras

La matriz DEBE (MUST) incluir `giros.registrar` (Administrador y Cobros) para ver lo adeudado a
las aseguradoras, su detalle, el historial y los comprobantes de giros y registrar giros, y
`giros.anular` (sólo Administrador) para anular un giro. Sin la acción, el API DEBE responder
`403 sin_permiso` (auditado) y la interfaz NO DEBE mostrar la pestaña Por pagar a aseguradoras ni
el botón de anular. Los valores de comisión del giro neto (HU-035) siguen la regla de
`comisiones.ver`: sin ella el API los entrega en `null` y la interfaz muestra sólo el valor neto.

#### Scenario: Cobros gira pero no anula y el asesor no ve lo adeudado

- **WHEN** un usuario de Cobros abre Cobros → Por pagar a aseguradoras y el comprobante de un giro
- **THEN** ve el resumen y puede registrar giros, pero no ve «Anular giro» y el API le responde `403` si intenta anular
- **AND** en una aseguradora que gira neto ve el valor neto a girar pero no la comisión descontada
- **AND** un asesor comercial no ve la pestaña Por pagar a aseguradoras, la ruta le responde «No tienes permiso» y el API le responde `403`
