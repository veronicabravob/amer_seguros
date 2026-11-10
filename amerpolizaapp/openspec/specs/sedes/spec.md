# Sedes

## Purpose
Registra las sedes (oficinas) de la agencia, garantiza que siempre haya exactamente una sede
principal, muestra cuántos usuarios tiene asignados cada una e impide eliminar una sede que
todavía tiene usuarios.

## Requirements

### Requirement: Registro de sede

El sistema DEBE (MUST) permitir al Administrador registrar una sede con nombre, correo, teléfono,
dirección y ciudad. La sede nueva DEBE aparecer en el listado con cero usuarios asignados. Los
demás roles DEBEN poder consultar el listado pero NO DEBEN poder crear, editar ni eliminar sedes
(`403`).

#### Scenario: Alta con nombre, correo y dirección válidos

- **WHEN** el Administrador guarda una sede con nombre, correo, teléfono, dirección y ciudad válidos
- **THEN** el sistema responde `201` con la sede creada
- **AND** la sede aparece en el listado con `0` usuarios asignados

#### Scenario: Un rol distinto de Administrador no puede crear sedes

- **WHEN** un Asesor comercial intenta crear una sede
- **THEN** el sistema responde `403` y no crea nada

### Requirement: Sede principal única

Cuando exista al menos una sede DEBE (MUST) haber exactamente una marcada como principal. La primera sede
registrada DEBE quedar principal automáticamente. Marcar una sede como principal DEBE desmarcar la
anterior. El sistema NO DEBE permitir desmarcar la única sede principal sin marcar otra.

#### Scenario: Marcar principal cuando ya existía otra

- **WHEN** el Administrador marca como principal una sede y ya existía otra sede principal
- **THEN** la sede anterior deja de ser principal automáticamente
- **AND** el listado muestra la etiqueta PRINCIPAL sólo en la sede recién marcada

#### Scenario: La primera sede queda principal

- **WHEN** el Administrador registra una sede y no existe ninguna otra
- **THEN** la sede queda marcada como principal aunque no se haya pedido

#### Scenario: No se puede desmarcar la única principal

- **WHEN** el Administrador edita la sede principal y quita la marca de principal
- **THEN** el sistema responde `409` indicando que debe marcar otra sede como principal primero
- **AND** la sede sigue siendo la principal

### Requirement: Nombre único y correo válido

El nombre de la sede DEBE (MUST) ser único sin distinguir mayúsculas, acentos ni espacios sobrantes. El
correo DEBE tener un formato válido. Ante un dato inválido el sistema NO DEBE guardar y DEBE
indicar el campo con el error.

#### Scenario: Formato de correo inválido

- **WHEN** el Administrador captura un correo con formato inválido y guarda
- **THEN** el sistema responde `422` con el campo `correo` marcado
- **AND** la interfaz marca el campo y no guarda la sede

#### Scenario: Nombre repetido

- **WHEN** el Administrador guarda una sede con el nombre de otra ya existente, escrito con otras mayúsculas
- **THEN** el sistema responde `409` con el campo `nombre` marcado y no crea la sede

### Requirement: Borrado protegido

El sistema NO DEBE (MUST NOT) eliminar una sede que tenga usuarios asignados y DEBE indicar cuántos usuarios
hay que reasignar primero. Una sede sin usuarios PUEDE eliminarse, salvo que sea la principal y
existan otras sedes.

#### Scenario: Sede con usuarios asignados

- **WHEN** el Administrador intenta eliminar una sede que tiene usuarios asignados
- **THEN** el sistema responde `409` con un mensaje que indica cuántos usuarios debe reasignar
- **AND** la sede sigue en el listado

#### Scenario: Sede sin usuarios

- **WHEN** el Administrador elimina una sede no principal sin usuarios asignados
- **THEN** el sistema responde `204` y la sede desaparece del listado

### Requirement: Conteo de usuarios calculado

El número de usuarios de cada sede DEBE (MUST) calcularse a partir de los usuarios asignados y NO DEBE
poder capturarse ni enviarse al crear o editar.

#### Scenario: El conteo refleja los usuarios asignados

- **WHEN** se consulta el listado de sedes y una sede tiene dos usuarios asignados
- **THEN** esa sede muestra `2` usuarios

### Requirement: Búsqueda de sedes

El listado DEBE (MUST) filtrar por el texto escrito en el buscador comparándolo con el nombre y con la
ciudad, sin distinguir mayúsculas ni acentos.

#### Scenario: Texto de nombre o ciudad

- **WHEN** el usuario escribe en el buscador parte del nombre o de la ciudad de una sede, sin acentos ni mayúsculas
- **THEN** el listado muestra sólo las sedes cuyo nombre o ciudad contienen ese texto
