## ADDED Requirements

### Requirement: Ficha del cliente

El sistema DEBE (MUST) mostrar en `/clientes/{id}` la ficha del cliente con nombre, tipo,
documento con su tipo, teléfono, correo, ciudad, dirección y estado, junto con el número de
pólizas asociadas. Cualquier usuario con sesión DEBE poder consultarla. Un borrador NO DEBE
abrirse como ficha.

#### Scenario: Apertura de /clientes/{id}

- **WHEN** el asesor abre `/clientes/{id}` de un cliente existente
- **THEN** ve nombre, tipo, documento, contacto, ciudad y estado del cliente

### Requirement: Pólizas del cliente

La ficha DEBE (MUST) listar las pólizas donde el cliente es tomador o asegurado, cada una con
número, ramo, aseguradora, prima y estado, y cada una DEBE abrir su detalle en `/polizas/{id}`.

#### Scenario: Cliente con pólizas asociadas

- **WHEN** el cliente tiene pólizas asociadas
- **THEN** la ficha lista cada póliza con número, ramo, aseguradora, prima y estado
- **AND** al hacer clic en una póliza se abre su detalle

### Requirement: Cliente sin pólizas

Cuando el cliente no tenga pólizas, el bloque DEBE (MUST) mostrar el estado vacío "Este cliente
aún no tiene pólizas" con la acción "Crear póliza" para los roles que pueden crear.

#### Scenario: Estado vacío con acción de crear póliza

- **WHEN** el cliente no tiene pólizas
- **THEN** el bloque muestra "Este cliente aún no tiene pólizas"
- **AND** ofrece la acción "Crear póliza"

### Requirement: Preferencias de notificación

Al cambiar un interruptor de notificación en la ficha, el sistema DEBE (MUST) guardar la
preferencia y reflejarla al recargar. Las preferencias DEBEN guardarse aunque el cliente no haya
autorizado el tratamiento de datos, avisando que sin autorización no se envían. El cambio DEBE
quedar en la actividad del cliente.

#### Scenario: Cambio de un interruptor y recarga

- **WHEN** el asesor cambia un interruptor de notificación
- **THEN** la preferencia queda guardada
- **AND** se refleja al recargar la ficha

### Requirement: Actividad reciente

La ficha DEBE (MUST) mostrar los últimos 10 eventos del cliente registrados en la bitácora, del
más reciente al más antiguo, con quién y cuándo.

#### Scenario: Más de diez eventos

- **WHEN** el cliente tiene más de 10 eventos en la bitácora
- **THEN** la actividad muestra sólo los 10 más recientes, del más reciente al más antiguo

### Requirement: Cliente inexistente

Al abrir un identificador que no corresponde a un cliente, el sistema DEBE (MUST) mostrar
"Cliente no encontrado" con un enlace al listado, en lugar de un error técnico.

#### Scenario: Identificador que no existe

- **WHEN** el asesor abre `/clientes/{id}` con un id que no existe
- **THEN** el sistema muestra "Cliente no encontrado" con un enlace al listado de clientes
