## MODIFIED Requirements

### Requirement: Número de póliza único

El número de póliza DEBE (MUST) ser único **dentro de cada aseguradora**, sin distinguir mayúsculas,
acentos ni espacios repetidos. Mientras se escribe el número en el paso 1, el asistente DEBE
consultar, con la aseguradora elegida, si ya existe una póliza con ese número:

- en la **misma aseguradora**: NO DEBE dejar avanzar y DEBE mostrar «Ya existe la póliza Nº X
  (aseguradora, cliente)» con el enlace «Ir a la póliza para subir los anexos»;
- en **otra aseguradora**: DEBE advertirlo con la póliza existente y el mismo enlace, sin impedir
  continuar;
- **sin aseguradora elegida**: DEBE avisar sin bloquear y volver a validar al elegirla.

El enlace abre la póliza existente en su pestaña Archivos. El backend DEBE rechazar el mismo número
en la misma aseguradora al emitir y al renovar con `409 numero_duplicado` en el campo `numero`, y
DEBE aceptar el mismo número en otra aseguradora.

#### Scenario: Número repetido en la misma aseguradora

- **WHEN** el asesor intenta guardar una póliza con un número que ya existe para la misma aseguradora
- **THEN** el sistema la rechaza con «Ya existe la póliza Nº X (aseguradora, cliente)» y no la crea

#### Scenario: Número repetido en otra aseguradora

- **WHEN** el asesor escribe un número que ya tiene una póliza de otra aseguradora y elige su aseguradora
- **THEN** el asistente advierte «Ya existe la póliza Nº X (aseguradora, cliente) en otra aseguradora» con el enlace a ella
- **AND** puede continuar, y el backend crea la póliza

#### Scenario: Número escrito antes de elegir la aseguradora

- **WHEN** el asesor escribe un número existente sin haber elegido la aseguradora y luego elige la misma de la póliza existente
- **THEN** primero se avisa sin bloquear y, al elegir la aseguradora, el aviso pasa a bloquear «Siguiente sección»

#### Scenario: Ir a la póliza existente

- **WHEN** el asesor usa el enlace «Ir a la póliza para subir los anexos»
- **THEN** se abre el detalle de la póliza existente en la pestaña Archivos
