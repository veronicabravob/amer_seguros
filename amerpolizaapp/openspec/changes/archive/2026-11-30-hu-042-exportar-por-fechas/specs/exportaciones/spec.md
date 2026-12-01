## ADDED Requirements

### Requirement: Exportación de pólizas por rango de fechas

Al exportar lo filtrado del listado de pólizas, el usuario DEBE (MUST) poder acotar por un rango de
fechas «Desde» / «Hasta» (ambos incluidos y opcionales: con uno solo el rango queda abierto) y
elegir a qué fecha aplica: fecha de expedición (por omisión) o inicio de vigencia. El rango DEBE
combinarse con los filtros activos del listado y quedar en la auditoría con ellos. Una fecha
inicial posterior a la final NO DEBE (MUST NOT) generar archivo: el API responde 422 en `desde` y
el diálogo no permite descargar. El rango no aplica a la exportación de la selección.

#### Scenario: Producción del mes

- **WHEN** el usuario exporta pólizas con «Desde» 01/11/2026 y «Hasta» 30/11/2026 sin cambiar la fecha
- **THEN** el archivo contiene sólo las pólizas expedidas entre esas dos fechas, ambas incluidas

#### Scenario: Rango combinado con los filtros del listado

- **WHEN** el listado está filtrado por una aseguradora y el usuario exporta con un rango por inicio de vigencia
- **THEN** el archivo contiene sólo las pólizas de esa aseguradora cuyo inicio de vigencia cae en el rango

#### Scenario: Fecha inicial posterior a la final

- **WHEN** el usuario escribe un «Desde» posterior al «Hasta»
- **THEN** el diálogo muestra «La fecha inicial no puede ser posterior a la final» y no permite descargar

#### Scenario: Ninguna póliza en el rango

- **WHEN** ninguna póliza del filtro cae en el rango
- **THEN** el sistema muestra «No hay registros para exportar» y no descarga ningún archivo

### Requirement: Cifras de la póliza en la exportación

La exportación de pólizas DEBE (MUST) incluir, además de las columnas del listado, el ramo
principal, la fecha de expedición, la prima neta antes de IVA, los gastos de expedición, el IVA de
la prima, la prima con IVA y el total a pagar, tal como quedaron liquidados en la póliza. Estas
columnas no se muestran en el listado en pantalla. Las de comisión siguen dependiendo de
`comisiones.ver` y van al final.

#### Scenario: Columnas de cifras

- **WHEN** un usuario exporta pólizas
- **THEN** el archivo tiene las columnas «Ramo principal», «Fecha de expedición», «Prima neta (antes de IVA)», «Gastos de expedición», «IVA», «Prima con IVA» y «Total a pagar»
- **AND** en cada fila la prima neta más el IVA es igual a la prima con IVA

## MODIFIED Requirements

### Requirement: Exportación del listado filtrado

Los listados de pólizas y de clientes DEBEN (MUST) permitir exportar los registros que cumplen los
filtros activos (todas las páginas), con las mismas columnas del listado en pantalla y en el mismo
orden; la exportación de pólizas agrega además las columnas de cifras de HU-042.

#### Scenario: Filtros activos

- **WHEN** el usuario exporta el listado de pólizas con el chip "Por vencer" activo
- **THEN** el archivo contiene exactamente las pólizas por vencer, con las columnas del listado

### Requirement: Nombre del archivo

El archivo descargado DEBE (MUST) llamarse con el módulo y la fecha del día (hora de Colombia) y la
extensión del formato, por ejemplo `polizas-2026-09-11.xlsx`. Si la exportación de pólizas usa un
rango de fechas, el nombre DEBE indicar la fecha a la que aplica y el rango en lugar de la fecha
del día, por ejemplo `polizas-expedidas-2026-11-01-a-2026-11-30.xlsx`,
`polizas-inicio-desde-2026-11-01.csv` o `polizas-expedidas-hasta-2026-11-30.xlsx`.

#### Scenario: Descarga con módulo y fecha

- **WHEN** se descarga el archivo sin rango de fechas
- **THEN** su nombre es `<modulo>-<AAAA-MM-DD>.<xlsx|csv>`

#### Scenario: Descarga con rango de fechas

- **WHEN** se descargan las pólizas expedidas del 01/11/2026 al 30/11/2026 en Excel
- **THEN** el archivo se llama `polizas-expedidas-2026-11-01-a-2026-11-30.xlsx`
