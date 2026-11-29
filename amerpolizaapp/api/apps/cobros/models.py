"""Módulo Cobros de la agencia (épica HU-033 a HU-037, design D10 y D12 de HU-033).

HU-033 no agrega modelos aquí: los datos por póliza (`Cuota`, `PagoCobro`, `AplicacionPago`) viven
en `apps.polizas` junto a la bitácora de HU-029. Las HU siguientes agregan en esta app los modelos
de agencia: `ReciboCaja` y `CuadreCaja` (HU-034), `GiroAseguradora` y `DetalleGiro` (HU-035),
`PagoComisionAseguradora` y `AplicacionComision` (HU-036), `LiquidacionVendedor` y
`DetalleLiquidacion` (HU-037).
"""
