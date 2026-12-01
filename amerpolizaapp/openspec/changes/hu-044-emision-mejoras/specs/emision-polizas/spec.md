## MODIFIED Requirements

### Requirement: Número de póliza único

El número de póliza DEBE (MUST) ser único en toda la agencia, **sin importar la aseguradora**, sin
distinguir mayúsculas, acentos ni espacios repetidos. Mientras se escribe el número en el paso 1,
el asistente DEBE consultar si ya existe y, si existe, NO DEBE dejar avanzar y DEBE mostrar «Ya
existe la póliza Nº X (aseguradora, cliente)» con el enlace «Ir a la póliza para subir los anexos»,
que abre esa póliza en su pestaña Archivos. El backend DEBE rechazar el número repetido al emitir
y al renovar con `409 numero_duplicado` en el campo `numero`, con el mismo mensaje.

#### Scenario: Número repetido en la misma aseguradora

- **WHEN** el asesor intenta guardar una póliza con un número que ya existe para la misma aseguradora
- **THEN** el sistema la rechaza con «Ya existe la póliza Nº X (aseguradora, cliente)» y no la crea

#### Scenario: Número repetido en otra aseguradora

- **WHEN** el asesor escribe en el paso 1 un número que ya tiene una póliza de otra aseguradora
- **THEN** el asistente muestra «Ya existe la póliza Nº X (aseguradora, cliente)» con el enlace «Ir a la póliza para subir los anexos»
- **AND** «Siguiente sección» no avanza, y el backend también lo rechaza con `409 numero_duplicado`

#### Scenario: Ir a la póliza existente

- **WHEN** el asesor usa el enlace «Ir a la póliza para subir los anexos»
- **THEN** se abre el detalle de la póliza existente en la pestaña Archivos

## ADDED Requirements

### Requirement: Crear el cliente desde el asistente

En el paso 1, quien tiene `clientes.crear` DEBE (MUST) poder crear el tomador sin salir del
asistente con «Crear cliente»: un diálogo con tipo de cliente, tipo y número de documento, nombres
y apellidos (persona) o razón social (empresa o consorcio), teléfono, correo y ciudad, con los
mismos mínimos y validaciones del alta de clientes. El diálogo DEBE mostrar el aviso de posibles
duplicados de HU-040 y permitir elegir uno de ellos como tomador. Al guardar, el cliente nace
Prospecto y queda elegido como tomador. Sin `clientes.crear` el botón NO DEBE mostrarse.

#### Scenario: Cliente nuevo desde el asistente

- **WHEN** el asesor no encuentra al cliente, abre «Crear cliente», completa los datos mínimos y guarda
- **THEN** el cliente se crea como Prospecto y queda elegido como cliente de la póliza

#### Scenario: Posible duplicado en el diálogo

- **WHEN** en el diálogo se escribe el nombre y el teléfono de un cliente ya registrado
- **THEN** el diálogo muestra «Este cliente podría estar ya registrado» con ese cliente y la opción de usarlo como tomador

#### Scenario: Sin permiso de crear clientes

- **WHEN** un usuario sin `clientes.crear` abre el asistente
- **THEN** no ve el botón «Crear cliente»

### Requirement: Observaciones al emitir

El asistente DEBE (MUST) ofrecer en el paso 2 un campo «Observaciones» de texto libre, opcional y
de hasta 2000 caracteres, que se muestra en el resumen del paso 4 y se guarda con la póliza. El
borrador DEBE conservarlo. Una renovación NO DEBE heredar las observaciones de la póliza anterior.

#### Scenario: Observaciones en el resumen y en la póliza

- **WHEN** el asesor escribe una observación en el paso 2 y confirma en el paso 4
- **THEN** el resumen muestra la observación y la póliza creada la conserva
