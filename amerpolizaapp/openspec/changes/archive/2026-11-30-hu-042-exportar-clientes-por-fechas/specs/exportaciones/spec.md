## ADDED Requirements

### Requirement: Exportación de clientes por fecha de alta

Al exportar lo filtrado del listado de clientes, el usuario DEBE (MUST) poder acotar por un rango
de fechas «Desde» / «Hasta» (ambos incluidos y opcionales) sobre la fecha de alta del cliente,
tomada como el día en Colombia. El rango DEBE combinarse con los filtros activos del listado,
quedar en la auditoría y el archivo DEBE incluir la columna «Fecha de alta». Una fecha inicial
posterior a la final NO DEBE (MUST NOT) generar archivo (422 en `desde`; el diálogo no permite
descargar). El rango no aplica a la exportación de la selección.

#### Scenario: Clientes dados de alta en un rango

- **WHEN** el usuario exporta los clientes de una ciudad con «Desde» 01/11/2026 y «Hasta» 30/11/2026
- **THEN** el archivo contiene sólo los clientes de esa ciudad dados de alta entre esas fechas, con su «Fecha de alta»
- **AND** se llama `clientes-alta-2026-11-01-a-2026-11-30.csv`

## MODIFIED Requirements

### Requirement: Exportación del listado filtrado

Los listados de pólizas y de clientes DEBEN (MUST) permitir exportar los registros que cumplen los
filtros activos (todas las páginas), con las mismas columnas del listado en pantalla y en el mismo
orden; la exportación de pólizas agrega además las columnas de cifras de HU-042 y la de clientes
la «Fecha de alta» al final.

#### Scenario: Filtros activos

- **WHEN** el usuario exporta el listado de pólizas con el chip "Por vencer" activo
- **THEN** el archivo contiene exactamente las pólizas por vencer, con las columnas del listado

### Requirement: Nombre del archivo

El archivo descargado DEBE (MUST) llamarse con el módulo y la fecha del día (hora de Colombia) y la
extensión del formato, por ejemplo `polizas-2026-09-11.xlsx`. Si la exportación usa un rango de
fechas, el nombre DEBE indicar la fecha a la que aplica y el rango en lugar de la fecha del día,
por ejemplo `polizas-expedidas-2026-11-01-a-2026-11-30.xlsx`,
`polizas-inicio-desde-2026-11-01.csv`, `polizas-expedidas-hasta-2026-11-30.xlsx` o
`clientes-alta-2026-11-01-a-2026-11-30.csv`.

#### Scenario: Descarga con módulo y fecha

- **WHEN** se descarga el archivo sin rango de fechas
- **THEN** su nombre es `<modulo>-<AAAA-MM-DD>.<xlsx|csv>`

#### Scenario: Descarga con rango de fechas

- **WHEN** se descargan las pólizas expedidas del 01/11/2026 al 30/11/2026 en Excel
- **THEN** el archivo se llama `polizas-expedidas-2026-11-01-a-2026-11-30.xlsx`
