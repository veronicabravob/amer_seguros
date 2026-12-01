# Control de acceso

## Purpose
Define qué puede ver y hacer cada perfil de la agencia (Administrador, Asesor comercial, Cobros,
Recepción) mediante una matriz única de acciones validada en el backend, que audita los intentos
denegados y oculta los valores de comisión a quien no puede verlos.

## Requirements

### Requirement: Alcance del perfil Administrador

El Administrador DEBE (MUST) tener todas las acciones de la matriz: ve y opera todos los módulos,
incluidos Cobros y Configuración, y ve los valores de comisión.

#### Scenario: Ingreso de un administrador

- **WHEN** un usuario con perfil Administrador inicia sesión
- **THEN** `GET /api/auth/me` incluye en `acciones` todas las acciones de la matriz
- **AND** el menú muestra Inicio, Clientes, Pólizas, Cobros y Configuración
- **AND** puede crear registros en los catálogos de Configuración

### Requirement: Alcance del perfil Asesor comercial

El Asesor comercial DEBE (MUST) ver Inicio, Clientes, Pólizas y Cobros, crear clientes y pólizas,
editar sólo las pólizas donde figura como asesor y consultar la cartera, la bitácora de cobro y
el listado Por cobrar en modo lectura (HU-029 CA-4, HU-033), sin registrar gestiones ni pagos. NO
DEBE ver Configuración ni los valores de comisión.

#### Scenario: Asesor sin Configuración y con edición limitada a sus pólizas

- **WHEN** un asesor comercial inicia sesión
- **THEN** el menú muestra Inicio, Clientes, Pólizas y Cobros, y no Configuración
- **AND** ve el botón "Crear póliza"
- **AND** la verificación de `polizas.editar` le permite una póliza donde es el asesor y le niega una de otro asesor
- **AND** `acciones` incluye `cobros.ver` y no `cobros.registrar`

### Requirement: Alcance del perfil Cobros

El perfil Cobros DEBE (MUST) consultar pólizas, la cartera, la bitácora de cobro y el listado Por
cobrar, y registrar gestiones y pagos, sin crear ni editar pólizas ni clientes.

#### Scenario: Lectura de pólizas y registro de gestiones de cobro

- **WHEN** un usuario de Cobros inicia sesión
- **THEN** `acciones` incluye `polizas.ver`, `cobros.ver` y `cobros.registrar`, y no `polizas.crear` ni `polizas.editar`
- **AND** el menú muestra la sección Cobros
- **AND** en Pólizas no ve los botones "Crear póliza", "Editar" ni "Renovar"
- **AND** al abrir `/polizas/nueva` la interfaz muestra "No tienes permiso para esta sección"

### Requirement: Alcance del perfil Recepción

Recepción DEBE (MUST) poder crear y consultar clientes y consultar pólizas, sin editar ni crear
pólizas y sin ver valores de comisión. Recepción NO DEBE editar clientes ya registrados: ni sus
datos, ni su estado, ni sus preferencias de notificación (`clientes.editar`). Sí DEBE poder
retomar, completar y descartar borradores de cliente (`clientes.crear`).

> **Decisión (integración E2 × E3, HU-020 CA-4):** la HU dice "puede **crear y consultar**
> clientes"; no menciona editar. Por eso la matriz no le da `clientes.editar` a Recepción, aunque
> E3 (HU-009..011) se lo permitía con sus tuplas de roles. Cada operación de `/api/clientes` se
> asigna así:
>
> | Operación | Acción |
> |---|---|
> | Listado, ficha, pólizas y actividad | `clientes.ver` |
> | Alta, validar documento y borradores (ver, retomar, completar, descartar) | `clientes.crear` |
> | Editar datos, preferencias de notificación y cambiar el estado | `clientes.editar` |
>
> Un borrador (HU-009 CA-6) todavía no es un cliente registrado: retomarlo es terminar un alta,
> así que basta `clientes.crear`. Las preferencias (HU-010 CA-4) cambian un cliente ya registrado,
> así que exigen `clientes.editar`. No se crea `clientes.cambiar_estado`: los perfiles que pueden
> cambiar el estado (HU-011) son exactamente los que tienen `clientes.editar`.

#### Scenario: Clientes y consulta de pólizas sin ver comisiones

- **WHEN** un usuario de Recepción inicia sesión
- **THEN** ve el botón "Crear cliente" y no el botón "Crear póliza"
- **AND** en la ficha de un cliente no ve "Editar" ni el cambio de estado, y los interruptores de notificación son de sólo lectura
- **AND** `PATCH /api/clientes/{id}/notificaciones` le responde `403` y el intento queda en la bitácora con la acción `clientes.editar`
- **AND** el detalle de una póliza no muestra la fila de comisión
- **AND** `GET /api/ramos` le devuelve las comisiones sin porcentaje ni gastos (`null`)

### Requirement: Denegación de acceso directo

Los permisos DEBEN (MUST) validarse en el backend en cada endpoint: ocultar un botón o un ítem del
menú no es control de acceso. Una ruta de la interfaz sin permiso DEBE mostrar "No tienes permiso
para esta sección" y el endpoint correspondiente DEBE responder `403` con código `sin_permiso`.

#### Scenario: Ruta o endpoint sin permiso responde 403

- **WHEN** un usuario sin permiso abre `/configuracion/aseguradoras` o llama a `POST /api/aseguradoras`
- **THEN** la interfaz muestra "No tienes permiso para esta sección"
- **AND** el API responde `403` con código `sin_permiso` y no crea nada

### Requirement: Auditoría de intentos denegados

Todo intento denegado por el API DEBE (MUST) quedar registrado en la bitácora con el usuario, la
acción solicitada, el método y la ruta.

#### Scenario: Un intento denegado queda en la bitácora

- **WHEN** un asesor comercial llama a `POST /api/sedes`
- **THEN** el sistema responde `403`
- **AND** la bitácora tiene un evento `acceso_denegado` atribuido a ese usuario con la acción `sedes.gestionar`

### Requirement: Comisiones sólo para el Administrador

Los valores de comisión DEBEN (MUST) ser visibles sólo para perfiles con `comisiones.ver`
(Administrador). Para los demás, el API NO DEBE entregarlos y la interfaz DEBE ocultar sus
campos, no mostrarlos vacíos. Las exportaciones de listados (HU-025) DEBEN aplicar la misma regla:
sin `comisiones.ver` el archivo no trae columnas de comisión, y las columnas se deciden en el
backend.

#### Scenario: El administrador ve las comisiones

- **WHEN** el Administrador consulta `GET /api/ramos` o el detalle de una póliza
- **THEN** cada comisión trae su porcentaje y sus gastos
- **AND** el detalle de la póliza muestra la fila de comisión

#### Scenario: Exportación sin permiso sobre comisiones

- **WHEN** un perfil sin `comisiones.ver` exporta el listado de pólizas
- **THEN** el archivo no incluye las columnas "% comisión" ni "Comisión"

### Requirement: Permisos de notificaciones al cliente

La matriz DEBE (MUST) incluir `notificaciones.enviar` (Administrador y Asesor comercial) para
enviar el aviso de vencimiento desde la selección de pólizas, y `notificaciones.procesar` (sólo
Administrador) para ejecutar el proceso diario desde el API. Cobros y Recepción NO DEBEN enviar
avisos.

#### Scenario: Cobros intenta enviar avisos

- **WHEN** un usuario de Cobros envía la acción masiva "Enviar aviso de vencimiento"
- **THEN** el backend responde `403 sin_permiso` y la interfaz no le muestra la acción

### Requirement: Permisos de caja

La matriz DEBE (MUST) incluir `caja.cuadrar` (Administrador y Cobros) para ver la caja en curso de
cualquier sede, cerrarla y consultar los cuadres, y `caja.anular` (sólo Administrador) para anular
recibos de caja. Emitir un recibo va con el registro del pago (`cobros.registrar`) y consultar o
imprimir recibos exige `cobros.ver`. Sin la acción, el API DEBE responder `403 sin_permiso`
(auditado) y la interfaz NO DEBE mostrar la caja ni el botón de anular.

#### Scenario: Cobros cuadra la caja pero no anula recibos

- **WHEN** un usuario de Cobros abre Cobros → Recibos y caja y el detalle de un recibo
- **THEN** ve la caja en curso con «Cerrar caja» y no ve «Anular recibo»
- **AND** el API le responde `403` si intenta anular el recibo
- **AND** un asesor comercial ve el listado de recibos sin la caja en curso y el API le responde `403` al pedir la caja

### Requirement: Permisos de giros a aseguradoras

La matriz DEBE (MUST) incluir `giros.registrar` (Administrador y Cobros) para ver lo adeudado a
las aseguradoras, su detalle, el historial y los comprobantes de giros y registrar giros, y
`giros.anular` (sólo Administrador) para anular un giro. Sin la acción, el API DEBE responder
`403 sin_permiso` (auditado) y la interfaz NO DEBE mostrar la pestaña Por pagar a aseguradoras ni
el botón de anular. Los valores de comisión del giro neto (HU-035) siguen la regla de
`comisiones.ver`: sin ella el API los entrega en `null` y la interfaz muestra sólo el valor neto.

#### Scenario: Cobros gira pero no anula y el asesor no ve lo adeudado

- **WHEN** un usuario de Cobros abre Cobros → Por pagar a aseguradoras y el comprobante de un giro
- **THEN** ve el resumen y puede registrar giros, pero no ve «Anular giro» y el API le responde `403` si intenta anular
- **AND** en una aseguradora que gira neto ve el valor neto a girar pero no la comisión descontada
- **AND** un asesor comercial no ve la pestaña Por pagar a aseguradoras, la ruta le responde «No tienes permiso» y el API le responde `403`

### Requirement: Permisos de comisiones por cobrar

La matriz DEBE (MUST) incluir `comisiones.cobrar` (sólo Administrador) para ver las comisiones por
cobrar a las aseguradoras, su detalle, el historial y los comprobantes de pagos de comisiones y
registrar pagos, y `comisiones.anular` (sólo Administrador) para anular un pago de comisiones. Todo
perfil con alguna de las dos DEBE tener `comisiones.ver` (HU-020 RN-2). Sin la acción, el API DEBE
responder `403 sin_permiso` (auditado) y la interfaz NO DEBE mostrar la pestaña Comisiones por
cobrar.

#### Scenario: Cobros y el asesor no ven las comisiones por cobrar

- **WHEN** un usuario de Cobros o un asesor comercial abre Cobros
- **THEN** no ve la pestaña Comisiones por cobrar, la ruta le responde «No tienes permiso» y el API le responde `403`

### Requirement: Permiso para cancelar pólizas

La matriz DEBE (MUST) incluir `polizas.cancelar`, hoy sólo para el Administrador, para cancelar una
póliza en vigor de cualquier asesor. Sin la acción, el API DEBE responder `403 sin_permiso`
(auditado) y la interfaz NO DEBE mostrar «Cancelar póliza».

#### Scenario: Sólo el Administrador cancela

- **WHEN** un asesor comercial, un usuario de Cobros y uno de Recepción abren una póliza vigente
- **THEN** ninguno ve «Cancelar póliza» y el API les responde `403`, mientras el Administrador sí puede cancelarla
