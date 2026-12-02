## ADDED Requirements

### Requirement: Anexos en la exportación de pólizas

La exportación de pólizas DEBE (MUST) traer una columna «Tipo de registro» («Póliza» o «Anexo N»)
y una columna «Motivo del anexo». La fila de cada póliza DEBE llevar sus cifras **iniciales** (sin
los anexos) y cada anexo DEBE ser una fila propia con los datos de su póliza, su fecha de
expedición y de inicio, el fin de la vigencia de la póliza, su motivo y sus cifras con signo (prima
neta, IVA, prima con IVA y total a pagar; gastos en cero; comisión con `comisiones.ver`). Con
rango de fechas, el anexo entra si **su** fecha (expedición o inicio, la misma que se eligió en
«Exportar por») cae en el rango y su póliza cumple los demás filtros, aunque la póliza no caiga en
el rango. Sin rango, o al exportar la selección, entran todos los anexos de las pólizas exportadas.

#### Scenario: Producción del mes con un anexo

- **WHEN** el usuario exporta por fecha de expedición el mes en curso y en ese mes se expidió un anexo de una póliza de un mes anterior
- **THEN** el archivo trae una fila «Anexo 1» con la prima del anexo y sus fechas, y no trae la fila de la póliza
- **AND** al exportar el mes de la póliza, su fila trae la prima inicial y no la del anexo
