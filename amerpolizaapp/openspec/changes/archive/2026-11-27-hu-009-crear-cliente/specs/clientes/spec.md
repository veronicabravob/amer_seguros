## ADDED Requirements

### Requirement: Elección del tipo de cliente

Al crear un cliente, el sistema DEBE (MUST) ofrecer tres tipos: Persona (cédula), Empresa (NIT) y
Consorcio o unión temporal. Para Empresa y Consorcio el formulario DEBE abrirse con tipo de
documento NIT y NO DEBE mostrar los campos de persona natural (nombres, apellidos, fecha de
nacimiento, género, estado civil). Sólo los roles Administrador, Asesor comercial y Recepción
DEBEN poder crear clientes (`403` para los demás).

#### Scenario: Selección de "Cliente empresa"

- **WHEN** el asesor elige "Cliente empresa" en el modal de tipo
- **THEN** el formulario se abre con tipo de documento NIT
- **AND** los campos de persona natural no se muestran

### Requirement: Alta de cliente con datos mínimos

El sistema DEBE (MUST) registrar un cliente cuando estén completos los mínimos de su tipo: para
Persona, tipo y número de documento, nombres, apellidos y teléfono; para Empresa y Consorcio,
NIT, razón social y teléfono. Todo cliente nuevo DEBE nacer en estado Prospecto, sin importar el
estado enviado, y el alta DEBE quedar en la bitácora. El ingreso mensual y el patrimonio, si se
informan, DEBEN ser numéricos no negativos.

#### Scenario: Datos mínimos completos y retorno al listado

- **WHEN** el asesor completa cédula, nombres, apellidos y teléfono de una persona y guarda
- **THEN** el cliente queda registrado en estado Prospecto
- **AND** el sistema regresa al listado con el filtro Prospectos y el cliente en la primera posición

#### Scenario: Faltan datos mínimos

- **WHEN** el asesor intenta crear el cliente sin alguno de los mínimos de su tipo
- **THEN** el sistema no lo crea y señala cada campo faltante

#### Scenario: Valores patrimoniales negativos

- **WHEN** se envía un ingreso mensual o un patrimonio negativo
- **THEN** el sistema responde `422` en ese campo y no crea el cliente

### Requirement: Documento obligatorio y único

El número de documento DEBE (MUST) ser obligatorio, tener el formato de su tipo (C.C. con dígitos,
NIT con dígito de verificación válido, C.E. y Pasaporte alfanuméricos) y ser único por agencia y
tipo de documento, ignorando puntos, guiones y espacios. El sistema DEBE ofrecer una consulta de
disponibilidad que la pantalla usa al salir del campo.

#### Scenario: Documento vacío o ya registrado

- **WHEN** el asesor guarda sin número de documento, o con uno ya registrado en la agencia
- **THEN** el sistema no crea el cliente
- **AND** señala el campo de documento con el mensaje correspondiente

#### Scenario: Consulta de disponibilidad del documento

- **WHEN** la pantalla consulta un documento ya registrado escrito sin puntos
- **THEN** el API responde que no está disponible con el mensaje "Ya existe un cliente con este documento"

### Requirement: Correo válido

Si se informa un correo, el sistema DEBE (MUST) exigir un formato válido; la pantalla NO DEBE
enviar el formulario mientras el correo sea inválido y el API DEBE rechazarlo con `422`.

#### Scenario: Formato de correo inválido

- **WHEN** el asesor captura un correo con formato inválido
- **THEN** el sistema marca el campo y no envía el formulario

### Requirement: Autorización de tratamiento de datos

Al activar "Autoriza tratamiento de datos", el sistema DEBE (MUST) guardar la marca con la fecha y
el usuario que la registró; al desactivarla DEBE limpiar ambos. Las preferencias de notificación
DEBEN guardarse siempre, pero sin autorización ninguna notificación automática se considera
enviable.

#### Scenario: Marca activada con fecha y usuario

- **WHEN** el asesor activa "Autoriza tratamiento de datos" y guarda
- **THEN** el cliente queda con la autorización, la fecha y el usuario que la registró

#### Scenario: Sin autorización no se notifica

- **WHEN** un cliente tiene una preferencia de notificación activa pero no autorizó el tratamiento de datos
- **THEN** el sistema considera que no se le puede enviar esa notificación

### Requirement: Transición automática a Cliente

Un Prospecto DEBE (MUST) pasar a estado Cliente cuando tiene su primera póliza vigente. La regla
DEBE vivir en un único servicio que la emisión de pólizas invoca, y la transición DEBE quedar en
la bitácora.

#### Scenario: Primera póliza vigente de un prospecto

- **WHEN** se registra la primera póliza vigente de un cliente en estado Prospecto
- **THEN** el cliente pasa a estado Cliente
- **AND** queda un evento de cambio de estado en la bitácora

### Requirement: Guardado como borrador

El sistema DEBE (MUST) permitir guardar un cliente como borrador aunque falten los mínimos,
validando sólo el formato de lo que se haya escrito. Un borrador NO DEBE aparecer en el listado
de clientes ni entre los seleccionables, y DEBE poder retomarse, completarse o descartarse.

#### Scenario: Campos mínimos incompletos

- **WHEN** el asesor guarda como borrador con los campos mínimos incompletos
- **THEN** el registro se conserva como borrador y no aparece en el listado de clientes
- **AND** puede retomarse después desde los borradores pendientes y completarse como cliente

### Requirement: Cancelación con cambios

Al cancelar o volver con cambios sin guardar, el sistema DEBE (MUST) pedir confirmación antes de
descartarlos. Sin cambios DEBE volver al listado sin preguntar.

#### Scenario: Confirmación antes de descartar

- **WHEN** el asesor presiona "Cancelar" con cambios sin guardar
- **THEN** el sistema pide confirmación antes de descartar
- **AND** si elige seguir editando conserva lo escrito
