# emision-polizas Specification

## Purpose
Define la emisión de pólizas con el asistente de cuatro pasos: validaciones por paso replicadas en
el backend, número único por aseguradora con advertencia entre aseguradoras (HU-044), total estimado calculado por el backend, emisión en
estado Vigente por el alta común, borrador privado recuperable, alta rápida del tomador y
observaciones de la póliza.

## Requirements

### Requirement: Avance secuencial del asistente

El sistema DEBE (MUST) guiar la emisión en cuatro pasos (Identificación, Vigencia y riesgo, Prima
y comisiones, Vendedor y resumen) con un índice lateral y la barra "Paso N de 4". Sólo DEBE
avanzar al paso siguiente cuando el paso actual está completo, y el índice DEBE marcar como
completados los pasos superados.

#### Scenario: Paso 1 completo y "Siguiente sección"

- **WHEN** el asesor completa los campos obligatorios del paso 1 y presiona "Siguiente sección"
- **THEN** avanza al paso 2, el índice marca el paso 1 como completado y la barra muestra "Paso 2 de 4"

### Requirement: Bloqueo por campos obligatorios

El asistente NO DEBE (MUST NOT) avanzar si faltan número de póliza, cliente, aseguradora o ramo, y
DEBE señalar cada campo faltante. El backend DEBE validar los mismos obligatorios al emitir y
responder `422` con el campo.

#### Scenario: Intento de avanzar sin datos

- **WHEN** el asesor intenta avanzar sin número de póliza, cliente, aseguradora o ramo
- **THEN** el asistente sigue en el paso 1 y señala los campos faltantes

### Requirement: Campos según el tipo de póliza

El asistente DEBE (MUST) mostrar los campos propios del tipo: "Tipo de colectivo" (Empleados,
Deudores, Estudiantes, Asociados o Empresarial) y "Número de asegurados" para Colectiva; "Criterio
de agrupación" y "Nº de pólizas a agrupar" para Agrupadora; "Riesgo" para Individual. Los
obligatorios de cada tipo DEBEN exigirse también en el backend. En la Colectiva con riesgos (o de
un ramo de vehículos) el número de asegurados NO DEBE escribirse: DEBE ser la cantidad de riesgos.

#### Scenario: Individual, Colectiva y Agrupadora

- **WHEN** el asesor selecciona el tipo "Colectiva", luego "Agrupadora" y luego "Individual"
- **THEN** con Colectiva aparecen "Tipo de colectivo" y "Número de asegurados", con Agrupadora "Criterio de agrupación" y "Nº de pólizas a agrupar", y con Individual el campo "Riesgo"

#### Scenario: Tipo de colectivo Empresarial

- **WHEN** el asesor elige Colectiva y el tipo de colectivo "Empresarial"
- **THEN** el asistente lo acepta y la póliza emitida queda con el tipo de colectivo "Empresarial"

### Requirement: Vigencia coherente

La fecha de fin DEBE (MUST) ser posterior a la de inicio (vigencia mínima de un día). La fecha de
expedición es libre frente al inicio: puede ser anterior, igual o posterior (HU-051, ajuste del
06-dic).

#### Scenario: Fecha de fin anterior o igual al inicio

- **WHEN** el asesor captura una fecha de fin anterior o igual a la de inicio
- **THEN** el sistema rechaza la fecha con "La fecha de fin debe ser posterior al inicio"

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

### Requirement: Total estimado en vivo

El paso 3 DEBE (MUST) mostrar el total estimado con IVA calculado por el backend, recalculado al
cambiar la prima neta y formateado en pesos colombianos. Los porcentajes de IVA y comisión y los
gastos DEBEN proponerse desde el ramo y la aseguradora y poder ajustarse; el porcentaje de
comisión sólo DEBE mostrarse a quien tiene `comisiones.ver`.

#### Scenario: Captura de la prima neta en el paso 3

- **WHEN** el asesor captura la prima neta en el paso 3
- **THEN** el total estimado con IVA se recalcula y se muestra formateado en pesos colombianos

### Requirement: Emisión de la póliza

Al confirmar en el paso 4, el sistema DEBE (MUST) crear la póliza en estado Vigente con la
liquidación calculada, asignada al **vendedor activo** elegido (HU-017: quien tiene `polizas.editar`
con alcance «Todas» —Administrador, Cobros y Técnico— puede elegir cualquier vendedor activo; un
perfil con alcance «Propias» sólo el vendedor enlazado a su cuenta), registrar el evento y, si
queda en vigor, convertir al Prospecto en Cliente. La cuenta dueña de la póliza es la enlazada al
vendedor o, si no tiene, quien emite. La póliza DEBE aparecer en el listado con la etiqueta NUEVA y
el asistente DEBE navegar a `/polizas`.

#### Scenario: Confirmación en el paso 4

- **WHEN** el asesor confirma en el paso 4
- **THEN** la póliza se crea en estado Vigente, aparece en el listado con la etiqueta NUEVA y el sistema navega a `/polizas`

#### Scenario: El Técnico elige cualquier vendedor

- **WHEN** un usuario Técnico sin vendedor enlazado llega al paso 4 del asistente
- **THEN** el selector le ofrece todos los vendedores activos

### Requirement: Borrador del asistente

Los datos capturados DEBEN (MUST) conservarse como borrador privado del usuario mientras llena el
asistente, y al volver DEBE poder retomarlos o descartarlos. Emitir la póliza DEBE borrar el
borrador.

#### Scenario: Abandono a medio camino

- **WHEN** el asesor abandona el asistente a medio camino y vuelve a `/polizas/nueva`
- **THEN** el asistente le ofrece retomar el borrador y, al retomarlo, recupera los datos y el paso donde iba

### Requirement: Cuenta sin vendedor en el asistente

Cuando la persona que emite no tiene ningún vendedor que asignar, el paso 4 del asistente DEBE
(MUST) mostrar un mensaje claro en lugar de un selector vacío: al Asesor comercial, «Tu cuenta no
está enlazada a un vendedor. Pide al Administrador que la enlace en Configuración › Usuarios.»; al
Administrador, que no hay vendedores activos y se crean en Configuración › Vendedores. La regla de
que el Asesor comercial sólo asigna el vendedor enlazado a su cuenta no cambia.

#### Scenario: Comercial sin vendedor enlazado

- **WHEN** un Asesor comercial sin vendedor enlazado llega al paso 4 del asistente
- **THEN** ve «Tu cuenta no está enlazada a un vendedor. Pide al Administrador que la enlace en Configuración › Usuarios.» y no un selector vacío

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

### Requirement: Fecha de expedición obligatoria

El paso 4 del asistente DEBE (MUST) pedir la «Fecha de expedición» como obligatoria (marcada con
asterisco) y sin valor propuesto. Sin ella NO DEBE crear la póliza y DEBE mostrar «La fecha de
expedición es obligatoria». El API de emisión DEBE responder `422` en `fecha_expedicion` con el
mismo mensaje cuando no llega, y `422` cuando su año está fuera de 1900–2100. La fecha de
expedición PUEDE ser posterior al inicio de la vigencia (la aseguradora expide una póliza cuya
vigencia ya empezó). La importación de cartera y los datos anteriores conservan su comportamiento
(la que falte se completa con inicio − 8 días).

#### Scenario: Paso 4 sin fecha de expedición

- **WHEN** el asesor llega al paso 4 y confirma sin escribir la fecha de expedición
- **THEN** el campo está vacío y marcado como obligatorio, el asistente muestra «La fecha de expedición es obligatoria» y no crea la póliza
- **AND** al escribir la fecha y confirmar, la póliza se crea con esa fecha de expedición

#### Scenario: API sin fecha de expedición

- **WHEN** se emite una póliza por el API sin `fecha_expedicion`
- **THEN** el API responde `422` en `fecha_expedicion` con «La fecha de expedición es obligatoria» y no crea la póliza

#### Scenario: Expedición posterior al inicio

- **WHEN** el asesor captura una fecha de inicio del 30 de noviembre y una de expedición del 5 de diciembre
- **THEN** el asistente y el API aceptan la póliza y la guardan con esa fecha de expedición
