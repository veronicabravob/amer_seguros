# notificaciones-cliente Specification

## Purpose
Define los avisos al cliente: el aviso automático de vencimiento por un proceso diario
idempotente, el respeto de la autorización de datos y de las preferencias por tipo, los reintentos
y el reporte al asesor, el envío manual desde la selección y el registro de cada envío.

## Requirements

### Requirement: Aviso de vencimiento

El sistema DEBE (MUST) enviar por correo al tomador un aviso cuando una póliza en vigor entra en
una ventana de aviso antes de su fecha de fin (por defecto 30 y 7 días) y el cliente tiene activo
el aviso de póliza por vencer. Cada envío DEBE quedar registrado en la actividad de la póliza y en
la del cliente.

#### Scenario: Póliza entra en los 30 días previos con aviso activo

- **WHEN** el proceso diario corre y una póliza vigente de un cliente con autorización y aviso activo vence dentro de 30 días
- **THEN** el cliente recibe el aviso de vencimiento en su correo
- **AND** la actividad de la póliza muestra "Aviso de póliza por vencer, 30 días enviado a" su correo

### Requirement: Respeto de la autorización de datos

Sin autorización de tratamiento de datos NO DEBE (MUST NOT) enviarse ninguna notificación al
cliente, ni automática ni manual, aunque sus interruptores de aviso estén activos. La regla se
valida en el servicio de envío, no en la interfaz.

#### Scenario: Cliente sin autorización con interruptores activos

- **WHEN** el proceso diario corre y el cliente de una póliza por vencer no autorizó el tratamiento de datos
- **THEN** no se le envía ningún aviso ni se registra un envío a su nombre

### Requirement: Sin duplicados

El mismo hecho notificable (póliza, vigencia y ventana) NO DEBE (MUST NOT) notificarse dos veces,
aunque el proceso se ejecute varias veces o en paralelo.

#### Scenario: Aviso ya enviado por el mismo hecho

- **WHEN** el proceso diario corre de nuevo después de haber enviado el aviso de una póliza
- **THEN** no se envía otro aviso por el mismo hecho y la actividad sigue mostrando un solo envío

### Requirement: Fallo de envío

Cuando el envío falla el sistema DEBE (MUST) registrarlo como fallido con el motivo, reintentarlo
hasta tres veces en las siguientes ejecuciones del proceso y, agotados los reintentos, reportarlo
al asesor de la póliza. Un correo vacío o inválido DEBE marcarse como fallido y reportarse sin
reintentos.

#### Scenario: Correo inválido o servicio caído

- **WHEN** el aviso no puede entregarse porque el correo del cliente es inválido o el servicio de correo no responde
- **THEN** el envío queda registrado como fallido con su motivo
- **AND** tras agotar los reintentos (o de inmediato si el correo es inválido) se avisa al asesor y la actividad de la póliza lo muestra

### Requirement: Preferencias por tipo de aviso

Cada tipo de aviso DEBE (MUST) respetar su propia preferencia del cliente: desactivar un tipo deja
de enviar ese tipo y no afecta a los demás.

#### Scenario: Desactivación de "cobros por vencer"

- **WHEN** el asesor desactiva "cobros por vencer" para un cliente con una póliza por vencer
- **THEN** el cliente sigue recibiendo el aviso de póliza por vencer

### Requirement: Proceso programado

Los avisos automáticos DEBEN (MUST) enviarse desde un proceso que se ejecuta una vez al día con un
programador externo (`manage.py enviar_avisos`), idempotente, que se puede simular sin enviar y
que el Administrador también puede disparar desde el API.

#### Scenario: Ejecución diaria

- **WHEN** el programador ejecuta `manage.py enviar_avisos`
- **THEN** se envían los avisos pendientes del día y se imprime un resumen con enviados, fallidos, ya registrados y omitidos

### Requirement: Envío manual desde la selección

El asesor DEBE (MUST) poder enviar el aviso de vencimiento a varias pólizas seleccionadas desde la
barra de acciones masivas, con confirmación y resultado por póliza; cada póliza cuyo cliente no
autorizó datos, desactivó el aviso o no tiene un correo válido DEBE fallar con ese motivo.

#### Scenario: Envío a una selección con un cliente sin autorización

- **WHEN** el asesor selecciona dos pólizas, una de un cliente sin autorización de datos, y confirma "Enviar aviso de vencimiento"
- **THEN** el sistema informa una póliza procesada y una no procesada con el motivo "El cliente no autorizó el tratamiento de datos"

### Requirement: Registro de cada envío

Cada envío DEBE (MUST) quedar registrado con fecha, canal, destinatario, origen y resultado, y
consultarse por cliente o por póliza en `GET /api/notificaciones`.

#### Scenario: Historial de un cliente

- **WHEN** se consulta el historial de notificaciones de un cliente
- **THEN** aparecen sus avisos del más reciente al más antiguo con fecha, canal, destinatario y resultado

### Requirement: Aviso de cobro por vencer

Cuando la agencia configura una ventana de aviso de cobro (días antes del vencimiento; vacía por
omisión, sin avisos), el proceso diario DEBE (MUST) enviar al tomador un aviso por cada cuota con
saldo de una póliza no cancelada que entra en la ventana, con la misma autorización de datos,
preferencia "cobros por vencer", registro sin duplicados, reintentos y actividad que el aviso de
vencimiento. El aviso NO DEBE incluir valores ni datos de otras personas.

#### Scenario: Cuota que vence dentro de la ventana

- **WHEN** la ventana de cobro es de 5 días y una cuota con saldo de un cliente con autorización y aviso de cobros activo vence en 3 días
- **THEN** el proceso diario le envía el aviso "cobro por vencer" con el número de la cuota y la póliza
- **AND** una segunda corrida el mismo día no lo repite
