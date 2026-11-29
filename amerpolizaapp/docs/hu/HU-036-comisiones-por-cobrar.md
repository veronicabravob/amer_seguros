# HU-036 — Comisiones por cobrar a las aseguradoras

|  |  |
|---|---|
| **Estado** | **Pendiente** (esbozo derivado del diseño de HU-033) |
| **Épica** | E10 — Cobros |
| **Prioridad** | Should |
| **Depende de** | HU-015, HU-018 (comisión congelada), HU-033 (cuotas pagadas) |

## Historia

**Como** administradora de la agencia
**quiero** saber qué comisiones me deben las aseguradoras por las primas ya pagadas y registrar
lo que me pagan
**para** cobrar a tiempo las comisiones y conciliar los pagos de cada aseguradora.

## Alcance (modelo de datos: design D12 de HU-033)

- La comisión se **causa** cuando la cuota se paga, por cualquiera de las dos vías (AMER o
  aseguradora directo): comisión causada de la cuota = `comision_neta × valor pagado de la cuota /
  total_pagar` (proporcional; redondeo al peso con residuo en el último abono). Se puede derivar o
  congelar en `ComisionCausada(cuota, valor, fecha)`.
- `PagoComisionAseguradora` (aseguradora, fecha, valor, referencia, retenciones) y
  `AplicacionComision` (pago de comisión, póliza o cuota, valor). Por cobrar = causada − aplicada.
- Si la aseguradora gira neto (HU-035), el giro mismo cuenta como comisión cobrada.
- Pestaña «Comisiones por cobrar» en `/cobros` (sólo con `comisiones.ver`, HU-020 RN-2).

## Criterios de aceptación

### CA-1 — Comisión causada al pagarse la cuota
**CUANDO** se paga una cuota de una póliza con comisión neta
**ENTONCES** la comisión proporcional a lo pagado queda causada y por cobrar a la aseguradora.

### CA-2 — Listado por aseguradora
**CUANDO** la administradora abre «Comisiones por cobrar»
**ENTONCES** ve por aseguradora la comisión causada, la cobrada y el saldo, con el detalle por póliza y cuota.

### CA-3 — Registrar el pago de comisiones
**CUANDO** registra un pago de comisiones de una aseguradora aplicándolo a pólizas o cuotas
**ENTONCES** el saldo por cobrar disminuye y el pago queda con su referencia y retenciones.

### CA-4 — Sin permiso de comisiones
**CUANDO** un perfil sin `comisiones.ver` entra a Cobros
**ENTONCES** no ve la pestaña ni el API le entrega valores de comisión (403).

## Nota de HU-035 (implementada)

- El giro neto ya existe: `Aseguradora.gira_neto` y, por cada `DetalleGiro` (giro → aplicación
  de pago → cuota), la comisión neta descontada en `DetalleGiro.comision`
  (`comision_neta × girado / total_pagar`, redondeada al peso). Esta HU debe contar como
  **cobrada** la Σ `DetalleGiro.comision` de giros con `estado = registrado` (un giro anulado
  deja de contar) y no pedir un `PagoComisionAseguradora` por esa parte.
- Los detalles pueden ser negativos (saldo a favor de un recibo anulado después de girar, con
  comisión negativa): las sumas quedan netas.
- La API de HU-035 ya oculta los valores de comisión sin `comisiones.ver` (HU-020 RN-2).
- Excluir también los pagos `sin_dato` (HU-039), como hace HU-035.
