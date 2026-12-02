# exportaciones Specification

## Purpose
Define la exportación a XLSX y CSV de los listados de pólizas y clientes: lo filtrado o lo
seleccionado, con las columnas del listado recortadas por rol, nombre con módulo y fecha, aviso
sin registros, límite síncrono y auditoría. Pólizas y clientes se exportan además por rango de
fechas (expedición o inicio de vigencia; fecha de alta) y las pólizas con las cifras de la
liquidación (prima neta, IVA, prima con IVA) y el ramo principal (HU-042).

## Requirements

### Requirement: Exportación del listado filtrado

Los listados de pólizas y de clientes DEBEN (MUST) permitir exportar los registros que cumplen los
filtros activos (todas las páginas), con las mismas columnas del listado en pantalla y en el mismo
orden; la exportación de pólizas agrega además las columnas de cifras de HU-042 y la de clientes
la «Fecha de alta» al final.

#### Scenario: Filtros activos

- **WHEN** el usuario exporta el listado de pólizas con el chip "Por vencer" activo
- **THEN** el archivo contiene exactamente las pólizas por vencer, con las columnas del listado

### Requirement: Exportación de la selección

Cuando hay registros seleccionados, la exportación desde la barra de acciones DEBE (MUST) incluir
sólo los registros seleccionados.

#### Scenario: Registros seleccionados

- **WHEN** el usuario selecciona dos pólizas y exporta desde la barra de acciones
- **THEN** el archivo contiene sólo esas dos pólizas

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

### Requirement: Columnas sensibles según rol

Las columnas de comisión DEBEN (MUST) incluirse sólo para los perfiles con `comisiones.ver`; las
columnas se deciden en el backend con la matriz de permisos.

#### Scenario: Usuario sin permiso sobre comisiones

- **WHEN** un asesor comercial exporta pólizas
- **THEN** el archivo no incluye las columnas "% comisión" ni "Comisión"
- **AND** el mismo archivo exportado por la administradora sí las incluye

### Requirement: Exportación vacía

Cuando no hay registros que exportar el sistema DEBE (MUST) avisarlo y NO DEBE generar archivo.

#### Scenario: Ningún registro que exportar

- **WHEN** el usuario intenta exportar un listado sin registros
- **THEN** el sistema muestra "No hay registros para exportar" y no descarga ningún archivo

### Requirement: Formatos de archivo

La exportación DEBE (MUST) ofrecer XLSX y CSV; el CSV usa coma como separador y codificación UTF-8
(con BOM). Ningún texto exportado DEBE poder ejecutarse como fórmula al abrir el archivo.

#### Scenario: Descarga en CSV

- **WHEN** el usuario elige CSV
- **THEN** recibe un archivo `.csv` UTF-8 separado por comas con el encabezado de las columnas

### Requirement: Límite de la exportación síncrona

Una exportación de más de 5 000 registros NO DEBE (MUST NOT) generarse en la misma petición: el
sistema DEBE pedir acotar los filtros (la generación en segundo plano queda para una versión
posterior).

#### Scenario: Más de 5 000 registros

- **WHEN** el filtro devuelve más de 5 000 registros
- **THEN** el sistema responde que la exportación es demasiado grande y no genera archivo

### Requirement: Auditoría de exportaciones

Cada exportación DEBE (MUST) quedar en la bitácora con el usuario, el módulo, el formato, los
filtros o la selección y el número de registros.

#### Scenario: Registro de una exportación

- **WHEN** un usuario descarga una exportación
- **THEN** la bitácora tiene un evento `exportar` con su usuario, los filtros y el número de registros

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
