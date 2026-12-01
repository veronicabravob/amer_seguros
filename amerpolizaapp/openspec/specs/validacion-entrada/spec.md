# validacion-entrada Specification

## Purpose
Límites de entrada comunes: ningún dato fuera de rango llega a la base de datos y el usuario
recibe siempre un error entendible (422), nunca un error interno.

## Requirements

### Requirement: Datos fuera de rango responden 422

El API DEBE (MUST) responder 422 con código `entrada_invalida` y un mensaje entendible cuando la
base de datos rechace un dato por longitud, dígitos o rango, o cuando un número se desborde. La
respuesta y el registro de errores NO DEBEN incluir el valor enviado ni el texto del motor.

#### Scenario: Texto más largo que la columna

- **WHEN** una escritura envía un texto más largo que su columna y la base lo rechaza
- **THEN** el API responde 422 `entrada_invalida` con el mensaje «Algún dato es demasiado largo o está fuera del rango permitido…»
- **AND** el log registra la ruta y el tipo de error, sin el valor

#### Scenario: Número desbordado

- **WHEN** un cálculo con el dato enviado desborda un entero o un decimal
- **THEN** el API responde 422 `entrada_invalida`

### Requirement: Esquemas de entrada no más laxos que el modelo

Cada esquema de alta o edición DEBE (MUST) declarar, para los campos que alimentan una columna, el
mismo largo máximo de texto, los mismos dígitos y decimales, un tope de entero dentro del rango de
la columna y las mismas opciones cuando la columna las tiene. Las excepciones (una entrada que el
servicio normaliza a una forma más corta, una opción que el servicio valida con su propio mensaje
por campo) DEBEN quedar listadas y justificadas en la prueba que lo verifica.

#### Scenario: Documento del cliente más largo que la columna

- **WHEN** se envía un documento de 21 caracteres al editar un cliente
- **THEN** el API responde 422 del esquema con el campo `documento` en el detalle

#### Scenario: Opción que el modelo no admite

- **WHEN** se registra una gestión de cobro con el canal «fax» o un pago con el medio «cheque»
- **THEN** el API responde 422 con el campo en el detalle y no guarda nada

#### Scenario: Conteo fuera del rango de un entero

- **WHEN** se emite una póliza colectiva con 10¹² asegurados
- **THEN** el API responde 422 del esquema

### Requirement: Fechas razonables

Las fechas de clientes, pagos de cuotas, recibos, giros, pagos de comisiones y gestiones de cobro
DEBEN (MUST) tener un año entre 1900 y 2100. La fecha de nacimiento además NO DEBE ser futura. El
error es un 422 con el campo y el mensaje «La fecha debe estar entre los años 1900 y 2100» (o «La
fecha no puede ser posterior a hoy»).

#### Scenario: Fecha de nacimiento de otro siglo

- **WHEN** se guarda un cliente con fecha de nacimiento 01/01/0001 o de 1850
- **THEN** el API responde 422 con el campo `fecha_nacimiento`

#### Scenario: Pago con fecha absurda

- **WHEN** se registra un pago de cuota, un giro o un pago de comisiones con año 1899 o anterior
- **THEN** el API responde 422 con el campo `fecha` y no se guarda nada

### Requirement: Búsquedas, listas y borradores con tope

El parámetro de búsqueda `q` de los listados NO DEBE (MUST NOT) pasar de 100 caracteres; las
cuotas elegidas en un giro o pago de comisiones, de 2000; las comisiones de un ramo, de 100; y el
borrador del asistente de pólizas, de 64 KB. Pasarse responde 422.

#### Scenario: Búsqueda demasiado larga

- **WHEN** se lista pólizas, clientes, aseguradoras, ramos, sedes, vendedores, usuarios, catálogos, Por cobrar o recibos con `q` de 101 caracteres
- **THEN** el API responde 422 con `["query", "q"]` en el detalle; con 100 caracteres responde 200

#### Scenario: Borrador gigante

- **WHEN** se guarda un borrador de póliza de más de 64 KB
- **THEN** el API responde 422 y el borrador anterior no cambia

### Requirement: Columnas normalizadas dentro de su ancho

Las columnas de búsqueda derivadas de un texto (nombre, ciudad, documento, número de póliza y
correo normalizados) NO DEBEN (MUST NOT) pasar del ancho de su columna aunque la normalización
alargue el texto (p. ej. «ß» → «ss»).

#### Scenario: Nombre con caracteres que se alargan

- **WHEN** se guarda una sede, cliente, vendedor, usuario, póliza o catálogo con el texto de origen al máximo y caracteres que se alargan al normalizar
- **THEN** se guarda sin error y su columna normalizada tiene como máximo el ancho de la columna

### Requirement: Importación robusta ante celdas fuera de rango

La importación DEBE (MUST) reportar como error de su fila o póliza una celda que no cabe en el
modelo y seguir con las demás: montos de más de 14 dígitos, NaN o infinitos; «n/N» con N mayor que
120 o con más de nueve dígitos; números de póliza de más de 40 caracteres o sin espacio para el
sufijo de un repetido; y cualquier error de la base al guardar una póliza de la cartera (que se
revierte sola, sin revertir las demás, también en la simulación). Los identificadores de más de
120 caracteres se guardan como su comienzo más una huella estable, y los nombres de motivo y las
observaciones se recortan al ancho del catálogo y a 2000 caracteres con aviso.

#### Scenario: Saldo con 13 dígitos enteros

- **WHEN** la cartera trae una póliza con saldo 1.000.000.000.000 y otra correcta
- **THEN** la primera queda en el reporte con «El valor supera el máximo permitido (14 dígitos)» y la segunda se ajusta

#### Scenario: Una póliza que la base rechaza

- **WHEN** al ajustar la cartera de una póliza la base de datos rechaza un valor
- **THEN** esa póliza queda reportada «No se pudo ajustar su cartera…» sin cambios y las demás se ajustan

#### Scenario: Número repetido sin espacio para el sufijo

- **WHEN** dos pólizas de la misma aseguradora traen el mismo número de 38 caracteres
- **THEN** la primera se importa y la segunda se reporta «…supera los 40 caracteres. No se importa: revísala a mano»

### Requirement: Observaciones del cliente dentro del límite

Las observaciones de un cliente NO DEBEN (MUST NOT) pasar de 2000 caracteres, tampoco al unificar
clientes ni al importarlos: lo que no cabe se recorta con la marca «… [recortado]» y el texto
completo queda en la bitácora (unificación) o en la procedencia (importación).

#### Scenario: Unificar clientes con observaciones largas

- **WHEN** se unifican dos clientes de 1500 caracteres de observaciones cada uno
- **THEN** el que se conserva queda con 2000 caracteres terminados en «… [recortado]» y se puede seguir editando

### Requirement: Límites en los formularios

Los formularios de cliente, usuario, vendedor, aseguradora, ramo, sede, catálogos simples, motivos
y el asistente de póliza DEBEN (MUST) impedir escribir más caracteres de los que admite el API y,
en la fecha de nacimiento, elegir una fecha posterior a hoy. Los límites del frontend DEBEN venir
de una sola lista verificada contra los del backend.

#### Scenario: Nombre de sede al límite

- **WHEN** se escribe el nombre de una sede
- **THEN** el campo no admite más de 80 caracteres
