# exportaciones Specification

## Purpose
Define la exportación a XLSX y CSV de los listados de pólizas y clientes: lo filtrado o lo
seleccionado, con las columnas del listado recortadas por rol, nombre con módulo y fecha, aviso
sin registros, límite síncrono y auditoría.

## Requirements

### Requirement: Exportación del listado filtrado

Los listados de pólizas y de clientes DEBEN (MUST) permitir exportar los registros que cumplen los
filtros activos (todas las páginas), con las mismas columnas del listado en pantalla y en el mismo
orden.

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
extensión del formato, por ejemplo `polizas-2026-09-11.xlsx`.

#### Scenario: Descarga con módulo y fecha

- **WHEN** se descarga el archivo
- **THEN** su nombre es `<modulo>-<AAAA-MM-DD>.<xlsx|csv>`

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
