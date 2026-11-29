## ADDED Requirements

### Requirement: Permisos de caja

La matriz DEBE (MUST) incluir `caja.cuadrar` (Administrador y Cobros) para ver la caja en curso de
cualquier sede, cerrarla y consultar los cuadres, y `caja.anular` (sólo Administrador) para anular
recibos de caja. Emitir un recibo va con el registro del pago (`cobros.registrar`) y consultar o
imprimir recibos exige `cobros.ver`. Sin la acción, el API DEBE responder `403 sin_permiso`
(auditado) y la interfaz NO DEBE mostrar la caja ni el botón de anular.

#### Scenario: Cobros cuadra la caja pero no anula recibos

- **WHEN** un usuario de Cobros abre Cobros → Recibos y caja y el detalle de un recibo
- **THEN** ve la caja en curso con «Cerrar caja» y no ve «Anular recibo»
- **AND** el API le responde `403` si intenta anular el recibo
- **AND** un asesor comercial ve el listado de recibos sin la caja en curso y el API le responde `403` al pedir la caja
