# emision-polizas Specification

## Purpose
Define la emisión de pólizas con el asistente de cuatro pasos: validaciones por paso replicadas en
el backend, número único por aseguradora, total estimado calculado por el backend, emisión en
estado Vigente por el alta común y borrador privado recuperable.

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

El asistente DEBE (MUST) mostrar los campos propios del tipo: "Tipo de colectivo" y "Número de
asegurados" para Colectiva; "Criterio de agrupación" y "Nº de pólizas a agrupar" para Agrupadora;
"Riesgo" para Individual. Los obligatorios de cada tipo DEBEN exigirse también en el backend.

#### Scenario: Individual, Colectiva y Agrupadora

- **WHEN** el asesor selecciona el tipo "Colectiva", luego "Agrupadora" y luego "Individual"
- **THEN** con Colectiva aparecen "Tipo de colectivo" y "Número de asegurados", con Agrupadora "Criterio de agrupación" y "Nº de pólizas a agrupar", y con Individual el campo "Riesgo"

### Requirement: Vigencia coherente

La fecha de fin DEBE (MUST) ser posterior a la de inicio (vigencia mínima de un día) y la fecha de
expedición NO DEBE ser posterior al inicio.

#### Scenario: Fecha de fin anterior o igual al inicio

- **WHEN** el asesor captura una fecha de fin anterior o igual a la de inicio
- **THEN** el sistema rechaza la fecha con "La fecha de fin debe ser posterior al inicio"

### Requirement: Número de póliza único

El número de póliza DEBE (MUST) ser único por aseguradora, sin distinguir mayúsculas, acentos ni
espacios repetidos. El backend DEBE rechazar el duplicado al emitir con `409 numero_duplicado` en
el campo `numero`.

#### Scenario: Número repetido en la misma aseguradora

- **WHEN** el asesor intenta guardar una póliza con un número que ya existe para la misma aseguradora
- **THEN** el sistema la rechaza con "Ya existe una póliza con este número en la aseguradora" y no la crea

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
liquidación calculada, asignada al **vendedor activo** elegido (HU-017: el Administrador puede
elegir cualquier vendedor activo; el Asesor comercial sólo el vendedor enlazado a su cuenta),
registrar el evento y, si queda en vigor, convertir al Prospecto en Cliente. La cuenta dueña de la
póliza es la enlazada al vendedor o, si no tiene, quien emite. La póliza DEBE aparecer en el
listado con la etiqueta NUEVA y el asistente DEBE navegar a `/polizas`.

#### Scenario: Confirmación en el paso 4

- **WHEN** el asesor confirma en el paso 4
- **THEN** la póliza se crea en estado Vigente, aparece en el listado con la etiqueta NUEVA y el sistema navega a `/polizas`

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
