## MODIFIED Requirements

### Requirement: Cifras de la póliza en la exportación

La exportación de pólizas DEBE (MUST) incluir, además de las columnas del listado, el ramo
principal y el subramo en columnas separadas, la fecha de expedición, la prima neta antes de IVA,
los gastos de expedición, el IVA de la prima, la prima con IVA y el total a pagar, tal como
quedaron liquidados en la póliza. «Ramo principal» trae sólo el principal y «Subramo» sólo el
subramo del catálogo (si el subramo repite el principal, ese mismo nombre; nunca vacío). Estas
columnas no se muestran en el listado en pantalla. Las de comisión siguen dependiendo de
`comisiones.ver` y van al final.

#### Scenario: Columnas de cifras

- **WHEN** un usuario exporta pólizas
- **THEN** el archivo tiene las columnas «Ramo principal», «Subramo», «Fecha de expedición», «Prima neta (antes de IVA)», «Gastos de expedición», «IVA», «Prima con IVA» y «Total a pagar»
- **AND** en cada fila la prima neta más el IVA es igual a la prima con IVA

#### Scenario: Ramo principal y subramo separados

- **WHEN** un usuario exporta una póliza del ramo «Autos/Vehículos · Livianos» y otra de «Salud · Salud»
- **THEN** la primera trae «Autos/Vehículos» en «Ramo principal» y «Livianos» en «Subramo», y la segunda «Salud» en ambas
