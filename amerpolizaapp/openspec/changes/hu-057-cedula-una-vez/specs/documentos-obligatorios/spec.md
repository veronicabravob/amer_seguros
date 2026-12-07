## MODIFIED Requirements

### Requirement: La cédula del cliente cumple el requisito
Si el tomador de la póliza tiene un archivo no eliminado con tipo de documento Cédula en su ficha
(HU-031) o en cualquiera de las pólizas en las que es tomador, el requisito de cédula SHALL darse
por cumplido: el asistente SHALL mostrar «Ya está en la ficha del cliente» o «Ya está en otra póliza
del cliente» en lugar de pedirla y el servidor no SHALL exigirla. Una cédula cargada con una póliza
SHALL guardarse en la póliza y, si la ficha del tomador no tiene cédula, también como copia en la
ficha. La copia y el original SHALL eliminarse por separado.

#### Scenario: Cédula ya registrada en el cliente
- **WHEN** se emite una póliza de Autos/Vehículos para un cliente que ya tiene su cédula en la ficha
- **THEN** el asistente indica «Ya está en la ficha del cliente» y basta con cargar la póliza y la tarjeta de propiedad

#### Scenario: Cédula entregada con otra póliza del mismo cliente
- **WHEN** se emite una póliza de Autos/Vehículos para un cliente cuya cédula sólo está en otra de sus pólizas
- **THEN** el asistente indica «Ya está en otra póliza del cliente» y la póliza se crea sin cargar la cédula

#### Scenario: La cédula cargada con la póliza queda en la ficha
- **WHEN** se emite una póliza cargando la cédula de un cliente que no tiene cédula en su ficha
- **THEN** la póliza tiene la cédula en sus archivos y la ficha del cliente tiene una copia

### Requirement: Indicador de documentos pendientes
Las pólizas existentes no SHALL bloquearse por documentos faltantes, ni cambiar su ramo o eliminar
uno de sus archivos SHALL impedirse. Una póliza cuya línea exige documentos que no tiene (sin
contar los eliminados, y contando la cédula del tomador que esté en su ficha o en cualquiera de sus
pólizas) SHALL mostrar «Documentos pendientes» en su detalle con la lista de los que faltan, y una
marca en su fila del listado de pólizas. El listado SHALL ofrecer un filtro que deje sólo las
pólizas con documentos pendientes.

#### Scenario: Póliza anterior sin documentos
- **WHEN** se abre una póliza de Autos/Vehículos registrada antes de esta funcionalidad y sin archivos
- **THEN** el detalle muestra «Documentos pendientes» con Póliza, Tarjeta de propiedad y Cédula

#### Scenario: Marca y filtro en el listado
- **WHEN** se filtra el listado de pólizas por «Documentos pendientes»
- **THEN** sólo aparecen pólizas con documentos pendientes, cada una con su marca

#### Scenario: Cargar el documento que faltaba
- **WHEN** se carga en la pestaña Archivos un documento del tipo que faltaba
- **THEN** ese documento deja de figurar como pendiente

#### Scenario: La cédula de otra póliza del cliente ya no es pendiente
- **WHEN** un cliente tiene dos pólizas de Autos/Vehículos y la cédula sólo está cargada en una
- **THEN** ninguna de las dos muestra la cédula en «Documentos pendientes» ni aparece por ella en el filtro

## ADDED Requirements

### Requirement: Completar las fichas con las cédulas de las pólizas
El sistema SHALL ofrecer un comando de administración que, para cada cliente sin cédula en su ficha
que tiene una cédula no eliminada en alguna de sus pólizas, copie la más reciente a su ficha. Por
omisión SHALL sólo simular e informar cuántas copiaría; SHALL escribir únicamente con `--aplicar`.

#### Scenario: Simulación por omisión
- **WHEN** se ejecuta el comando sin `--aplicar`
- **THEN** informa cuántos clientes recibirían la copia y no crea ningún archivo

#### Scenario: Aplicar
- **WHEN** se ejecuta el comando con `--aplicar`
- **THEN** cada cliente sin cédula en la ficha que la tiene en una póliza queda con una copia en su ficha y otra ejecución no copia nada más
