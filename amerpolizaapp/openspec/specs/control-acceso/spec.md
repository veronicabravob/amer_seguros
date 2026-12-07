# Control de acceso

## Purpose
Define qué puede ver y hacer cada perfil de la agencia (Administrador, Asesor comercial, Cobros,
Técnico, antes Recepción) mediante una matriz única de acciones validada en el backend, que audita los intentos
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
backend. La regla aplica también a los formularios de Configuración que gestionan otros perfiles
(ramos y vendedores): sin `comisiones.ver` no se muestran los porcentajes de comisión ni los gastos
por defecto, y al guardar se conservan los valores existentes (en un registro nuevo quedan en 0).

#### Scenario: El administrador ve las comisiones

- **WHEN** el Administrador consulta `GET /api/ramos` o el detalle de una póliza
- **THEN** cada comisión trae su porcentaje y sus gastos
- **AND** el detalle de la póliza muestra la fila de comisión

#### Scenario: Exportación sin permiso sobre comisiones

- **WHEN** un perfil sin `comisiones.ver` exporta el listado de pólizas
- **THEN** el archivo no incluye las columnas "% comisión" ni "Comisión"

#### Scenario: El Técnico edita un ramo sin ver sus comisiones

- **WHEN** un usuario Técnico edita un ramo con comisión del 12 % con una aseguradora y guarda otro cambio
- **THEN** el formulario no muestra el porcentaje ni los gastos de la comisión
- **AND** la comisión del ramo sigue en 12 %

### Requirement: Permisos de notificaciones al cliente

La matriz DEBE (MUST) incluir `notificaciones.enviar` (Administrador, Asesor comercial y Técnico)
para enviar el aviso de vencimiento desde la selección de pólizas, y `notificaciones.procesar`
(sólo Administrador) para ejecutar el proceso diario desde el API. Cobros NO DEBE enviar avisos.

#### Scenario: Cobros intenta enviar avisos

- **WHEN** un usuario de Cobros envía la acción masiva "Enviar aviso de vencimiento"
- **THEN** el backend responde `403 sin_permiso` y la interfaz no le muestra la acción

### Requirement: Permisos de caja

La matriz DEBE (MUST) incluir `caja.cuadrar` (Administrador y Cobros) para ver la caja en curso de
cualquier sede, cerrarla y consultar los cuadres, y `caja.anular` (Administrador y Cobros) para
anular recibos de caja. Emitir un recibo va con el registro del pago (`cobros.registrar`) y
consultar o imprimir recibos exige `cobros.ver`. Sin la acción, el API DEBE responder
`403 sin_permiso` (auditado) y la interfaz NO DEBE mostrar la caja ni el botón de anular.

#### Scenario: Cobros cuadra la caja pero no anula recibos

- **WHEN** un usuario de Cobros abre Cobros → Recibos y caja y el detalle de un recibo
- **THEN** ve la caja en curso con «Cerrar caja» y ve «Anular recibo»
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

La matriz DEBE (MUST) incluir `polizas.cancelar` (Administrador, Cobros y Técnico) para cancelar y
reactivar una póliza de cualquier asesor. Sin la acción, el API DEBE responder `403 sin_permiso`
(auditado) y la interfaz NO DEBE mostrar «Cancelar póliza».

#### Scenario: Sólo el Administrador cancela

- **WHEN** un asesor comercial abre una póliza vigente
- **THEN** no ve «Cancelar póliza» y el API le responde `403`, mientras el Administrador, Cobros y el Técnico sí pueden cancelarla

### Requirement: Asesor comercial en modo consulta

El Asesor comercial DEBE (MUST) ver Inicio (sólo su cartera), Clientes, Pólizas y Cobros en modo
consulta: ve clientes, pólizas, la cartera, la bitácora de cobro y el listado Por cobrar, y envía
avisos de vencimiento (`notificaciones.enviar`). NO DEBE crear ni editar clientes ni pólizas
(`clientes.crear`, `clientes.editar`, `polizas.crear`, `polizas.editar`), ni registrar gestiones o
pagos, ni ver Configuración ni los valores de comisión. Conserva la lectura de aseguradoras, ramos,
sedes y catálogos (`*.ver`) que usan los filtros y el detalle de las pantallas que sí ve (HU-049
RN-4).

#### Scenario: Asesor sólo consulta

- **WHEN** un asesor comercial inicia sesión
- **THEN** el menú muestra Inicio, Clientes, Pólizas y Cobros, y no Configuración
- **AND** no ve «Crear póliza» en Pólizas ni «Nuevo cliente» en Clientes
- **AND** `POST /api/clientes` y `POST /api/polizas` le responden `403` con código `sin_permiso`
- **AND** `acciones` incluye `cobros.ver` y `notificaciones.enviar`, y no `cobros.registrar` ni `polizas.editar`

### Requirement: Cobros opera pólizas, clientes y caja

El perfil Cobros DEBE (MUST) consultar y operar clientes y pólizas de cualquier asesor (crear,
editar, cancelar y reactivar), consultar la cartera, la bitácora de cobro y el listado Por cobrar,
registrar gestiones y pagos, cuadrar la caja y anular recibos, registrar giros a las aseguradoras
y gestionar vendedores. NO DEBE anular giros, enviar avisos, ver comisiones ni gestionar usuarios,
sedes o catálogos.

#### Scenario: Cobros opera pólizas y clientes

- **WHEN** un usuario de Cobros inicia sesión
- **THEN** `acciones` incluye `polizas.crear`, `polizas.editar`, `polizas.cancelar`, `clientes.editar`, `cobros.registrar`, `caja.anular` y `vendedores.gestionar`
- **AND** `acciones` no incluye `giros.anular`, `notificaciones.enviar`, `comisiones.ver`, `usuarios.ver` ni `sedes.gestionar`
- **AND** en Pólizas ve el botón "Crear póliza"

### Requirement: Alcance del perfil Técnico

El perfil Técnico (antes Recepción) DEBE (MUST) consultar y operar clientes y pólizas de cualquier
asesor (crear, editar, cancelar y reactivar), enviar avisos, consultar la cartera y registrar
pagos, gestionar vendedores y los catálogos de pólizas (aseguradoras, ramos, ramos principales,
coberturas, motivos de estado de póliza y estados de siniestros). NO DEBE cuadrar la caja, anular
recibos, girar a las aseguradoras, ver comisiones ni gestionar usuarios, sedes o tipos de
afiliación. Las cuentas que tenían el perfil Recepción DEBEN quedar con el perfil Técnico, y un
perfil que no está en la matriz NO DEBE tener ninguna acción.

#### Scenario: El Técnico gestiona catálogos de pólizas y vendedores

- **WHEN** un usuario Técnico inicia sesión
- **THEN** `GET /api/auth/me` trae `rol` «Técnico» y `acciones` incluye `aseguradoras.gestionar`, `ramos.gestionar`, `parametros.gestionar`, `vendedores.gestionar`, `polizas.crear` y `cobros.registrar`
- **AND** `acciones` no incluye `usuarios.ver`, `sedes.gestionar`, `afiliacion.gestionar`, `caja.cuadrar`, `giros.registrar` ni `comisiones.ver`
- **AND** `POST /api/sedes` le responde `403` y `POST /api/parametros/coberturas` le responde `201`

#### Scenario: Perfil Recepción heredado

- **WHEN** una cuenta conserva en la base un perfil que no está en la matriz (p. ej. «Recepción»)
- **THEN** `acciones` y `permisos` llegan vacíos y todo endpoint protegido le responde `403`

### Requirement: Configuración según las tarjetas del perfil

La sección Configuración DEBE (MUST) estar disponible (`configuracion.ver`) para todo perfil que
gestione al menos una de sus tarjetas, y el panel DEBE mostrar sólo las tarjetas que el perfil puede
usar, ocultando los grupos que quedan vacíos: Usuarios (`usuarios.ver`), Sedes (`sedes.gestionar`),
Vendedores (`vendedores.ver`), Comisiones por vendedor (`comisiones.ver`), Tipos de afiliación
(`afiliacion.gestionar`), Aseguradoras (`aseguradoras.gestionar`), Ramos y Ramos principales
(`ramos.gestionar`), Coberturas, Motivos y Estados de siniestros (`parametros.gestionar`) y las de
Comunicaciones (`usuarios.gestionar`). Abrir por la ruta directa una tarjeta sin su acción DEBE
mostrar "No tienes permiso para esta sección".

#### Scenario: Panel del Técnico

- **WHEN** un usuario Técnico abre `/configuracion`
- **THEN** ve las seis tarjetas de «Catálogos de pólizas» y la de Vendedores, y no ve Usuarios, Sedes, Comisiones por vendedor, Tipos de afiliación ni Comunicaciones
- **AND** al abrir `/configuracion/usuarios` o `/configuracion/sedes` ve "No tienes permiso para esta sección"

#### Scenario: Panel de Cobros

- **WHEN** un usuario de Cobros abre `/configuracion`
- **THEN** ve sólo la tarjeta Vendedores
