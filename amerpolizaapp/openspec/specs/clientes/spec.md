# Clientes

## Purpose
Gestiona los clientes de la agencia (personas, empresas y consorcios): su listado con búsqueda,
filtros combinables y paginación del lado del servidor, su alta, su ficha y su edición con el
ciclo de estados y la trazabilidad de los cambios.

## Requirements

### Requirement: Listado inicial de clientes

El sistema DEBE (MUST) mostrar en `/clientes` la tabla de clientes de la agencia, paginada del
lado del servidor con 25 registros por página, ordenada del más reciente al más antiguo, con el
conteo de resultados y el total de la agencia en el encabezado. Cada fila DEBE mostrar nombre,
tipo, documento con su tipo, teléfono y correo, ciudad, número de pólizas y estado. El conteo de
pólizas DEBE calcularse desde las pólizas asociadas, sin una consulta por fila. Cualquier usuario
con sesión DEBE poder consultar el listado.

#### Scenario: Apertura de /clientes

- **WHEN** el asesor abre `/clientes`
- **THEN** ve la tabla con los clientes de su agencia y la primera página de resultados
- **AND** el encabezado muestra el conteo de resultados y el total de clientes de la agencia

#### Scenario: Paginación del lado del servidor

- **WHEN** la consulta tiene más de 25 resultados
- **THEN** el API devuelve sólo los 25 de la página pedida junto con el total y el número de páginas
- **AND** la pantalla permite pasar a la página siguiente

### Requirement: Filtro por estado

El sistema DEBE (MUST) ofrecer los chips Todos, Clientes, Prospectos e Inactivos, cada uno con su
contador. Los contadores DEBEN reflejar la búsqueda, el tipo y la ciudad aplicados, pero no el
estado elegido. Al elegir un chip, la tabla y el conteo del encabezado DEBEN actualizarse.

#### Scenario: Chip "Prospectos"

- **WHEN** el asesor selecciona el chip "Prospectos"
- **THEN** la tabla muestra sólo clientes en estado Prospecto
- **AND** el conteo del encabezado se actualiza al número de prospectos

### Requirement: Búsqueda por nombre, documento o correo

El sistema DEBE (MUST) filtrar los clientes cuyo nombre, documento o correo contengan el texto
buscado, sin distinguir mayúsculas ni acentos. En el documento DEBEN ignorarse los puntos y el
guion. Una empresa o consorcio DEBE encontrarse también por el número de documento de su
representante legal (no por su nombre).

#### Scenario: Texto parcial sin distinguir mayúsculas

- **WHEN** el asesor escribe en el buscador una parte del nombre en otras mayúsculas o sin tilde
- **THEN** la tabla muestra sólo los clientes cuyo nombre, documento o correo contienen ese texto

#### Scenario: Búsqueda por documento sin puntos

- **WHEN** el asesor busca los dígitos de un documento sin los puntos
- **THEN** la tabla muestra el cliente con ese documento

#### Scenario: Búsqueda por la cédula del representante legal

- **WHEN** el asesor busca los dígitos de la cédula del representante legal de una empresa
- **THEN** la tabla muestra esa empresa

### Requirement: Combinación de filtros

Los filtros de estado, búsqueda, tipo y ciudad DEBEN (MUST) combinarse: la tabla muestra sólo los
clientes que cumplen todas las condiciones aplicadas.

#### Scenario: Chip "Clientes" más ciudad "Duitama"

- **WHEN** el asesor aplica el chip "Clientes" y además filtra por ciudad "Duitama"
- **THEN** la tabla muestra únicamente los clientes en estado Cliente de Duitama

### Requirement: Resultado vacío

Cuando ningún cliente cumpla los criterios, el sistema DEBE (MUST) mostrar un estado vacío con la
acción "Limpiar filtros", que restablece la búsqueda, el chip, el tipo y la ciudad.

#### Scenario: Ningún cliente cumple los criterios

- **WHEN** ningún cliente cumple los criterios aplicados
- **THEN** la tabla muestra el estado vacío con la acción "Limpiar filtros"
- **AND** al usarla vuelve a mostrarse el listado completo

### Requirement: Apertura del detalle

El sistema DEBE (MUST) navegar a `/clientes/{id}` al hacer clic en una fila o en su botón de ver.

#### Scenario: Clic en la fila o en el botón de ver

- **WHEN** el asesor hace clic en una fila o en el botón de ver
- **THEN** el sistema navega a `/clientes/{id}` del cliente elegido

### Requirement: Distintivo por tipo

Cada fila DEBE (MUST) mostrar la etiqueta de su tipo (PERSONA, EMPRESA o CONSORCIO) y un avatar
con las iniciales del nombre, con el color del tipo. Un cliente Inactivo DEBE verse atenuado y NO
DEBE ofrecerse como cliente seleccionable para nuevas pólizas.

#### Scenario: Persona, Empresa y Consorcio con su etiqueta y avatar

- **WHEN** el listado incluye una persona, una empresa y un consorcio
- **THEN** cada fila muestra la etiqueta de tipo correspondiente
- **AND** el avatar muestra las iniciales del nombre

#### Scenario: Cliente inactivo atenuado y no seleccionable

- **WHEN** el listado incluye un cliente Inactivo
- **THEN** su fila se muestra atenuada
- **AND** el cliente no aparece entre los clientes seleccionables para nuevas pólizas

### Requirement: Elección del tipo de cliente

Al crear un cliente, el sistema DEBE (MUST) ofrecer tres tipos: Persona (cédula), Empresa (NIT) y
Consorcio o unión temporal. Para Empresa y Consorcio el formulario DEBE abrirse con tipo de
documento NIT y NO DEBE mostrar los campos de persona natural (nombres, apellidos, fecha de
nacimiento, género, estado civil). Sólo los perfiles con `clientes.crear` (Administrador, Cobros y
Técnico, HU-049) DEBEN poder crear clientes, validar el documento y guardar, retomar, completar o
descartar borradores (`403` para los demás, incluido el Asesor comercial).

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
quedar en la actividad del cliente. Cambiar preferencias modifica un cliente existente: exige
`clientes.editar` (HU-020); sin él los interruptores se muestran en sólo lectura y el API responde
`403`.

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

### Requirement: Edición de datos del cliente

El sistema DEBE (MUST) permitir a los perfiles con `clientes.editar` (Administrador, Cobros y
Técnico, HU-049; el Asesor comercial no) editar los datos del cliente con las mismas reglas del alta
(mínimos, formato y unicidad del documento, correo válido, números no negativos). El cambio DEBE
persistirse, verse en la ficha y registrarse en la actividad del cliente. El tipo de cliente y el
estado NO DEBEN cambiarse desde la edición.

#### Scenario: Cambio de teléfono o correo

- **WHEN** el asesor cambia el teléfono o el correo del cliente y guarda
- **THEN** el sistema persiste el cambio y lo muestra en la ficha
- **AND** registra el evento en la actividad del cliente

### Requirement: Documento no editable con pólizas

El sistema NO DEBE (MUST NOT) permitir cambiar el tipo o el número de documento de un cliente con
pólizas emitidas; DEBE responder indicando que se requiere una corrección administrativa. Sin
pólizas emitidas el documento se puede corregir.

#### Scenario: Intento de cambiar el documento

- **WHEN** el asesor intenta cambiar el número de documento de un cliente con pólizas emitidas
- **THEN** el sistema lo impide
- **AND** indica que debe solicitarse una corrección administrativa

### Requirement: Ciclo de estado del cliente

El sistema DEBE (MUST) permitir sólo las transiciones Prospecto → Cliente, Cliente → Inactivo e
Inactivo → Cliente, y DEBE rechazar cualquier otra. Sólo los perfiles con `clientes.editar`
(Administrador, Cobros y Técnico) DEBEN poder cambiar el estado. Un cliente Inactivo DEBE dejar de
aparecer en el selector de nuevas pólizas y DEBE conservarse en el histórico.

#### Scenario: Cambio de estado a Inactivo

- **WHEN** el asesor cambia el estado de un cliente a Inactivo
- **THEN** el cliente deja de aparecer en el selector de nuevas pólizas
- **AND** se conserva en el listado de inactivos y en su ficha

#### Scenario: Transición no permitida

- **WHEN** se intenta pasar un cliente a un estado que no está en las transiciones permitidas
- **THEN** el sistema lo rechaza y el estado no cambia

### Requirement: Inactivación bloqueada

El sistema NO DEBE (MUST NOT) inactivar un cliente con pólizas vigentes y DEBE informar cuántas
pólizas vigentes tiene.

#### Scenario: Cliente con pólizas vigentes

- **WHEN** el asesor intenta inactivar un cliente con pólizas vigentes
- **THEN** el sistema lo impide
- **AND** informa cuántas pólizas vigentes tiene

### Requirement: Trazabilidad del cambio

Toda edición con cambios y todo cambio de estado DEBEN (MUST) quedar registrados con quién lo
hizo, cuándo y qué campos cambiaron, con su valor anterior y el nuevo.

#### Scenario: Cualquier guardado registra autor, fecha y campos

- **WHEN** el asesor guarda un cambio en el cliente
- **THEN** queda registrado quién lo hizo y cuándo
- **AND** qué campos cambiaron, con el valor anterior y el nuevo

### Requirement: Aviso de posibles duplicados en el alta

Al crear un cliente la pantalla DEBE (MUST) avisar de los clientes registrados con el mismo nombre
(sin mayúsculas, acentos ni puntuación sobrante, de al menos dos palabras), el mismo teléfono o
correo (si no los comparten más de tres clientes), el mismo número de documento con cualquier tipo
o un documento casi igual con el mismo nombre, con un enlace a la ficha de cada uno y el motivo.
El aviso NO DEBE impedir crear el cliente.

#### Scenario: Mismo nombre y teléfono

- **WHEN** se escriben los nombres, apellidos y teléfono de un cliente ya registrado sin documento
- **THEN** el formulario muestra «Este cliente podría estar ya registrado» con su nombre enlazado a la ficha y los motivos «Mismo nombre, Mismo teléfono»
- **AND** el usuario puede crear el cliente de todas formas

#### Scenario: Mismo número con otro tipo de documento

- **WHEN** se escribe un número de documento que ya tiene un cliente con otro tipo
- **THEN** el aviso lo lista con el motivo «Mismo número de documento con otro tipo»

### Requirement: Unificación de clientes duplicados

Un comando DEBE (MUST) unir clientes duplicados en uno que se conserva: simulación por omisión, una
transacción con `--aplicar` y seguro de repetir. DEBE mover al que se conserva toda relación con
los absorbidos (pólizas como tomador y asegurado, archivos, notificaciones y la procedencia de la
importación), completar sus campos vacíos sin sobrescribir, guardar lo distinto en sus
observaciones, dejar constancia en la bitácora de cada uno y borrar los absorbidos. Con
`--documento` fija el documento confirmado. NO DEBE unir clientes de tipo distinto (salvo un
absorbido sin documento), de nombre distinto, con documentos válidos distintos o con NIT de otra
base. Con `--sugerir` DEBE listar, sin cambiar nada, los posibles duplicados clasificados en
claros, ambiguos y homónimos con su evidencia.

#### Scenario: Unir sin perder nada

- **WHEN** se unifica un cliente sin documento con dos registros creados desde pólizas
- **THEN** el que se conserva tiene las pólizas, archivos, notificaciones y procedencia de los otros
- **AND** sus observaciones guardan los documentos y nombres descartados y los absorbidos ya no existen

#### Scenario: Personas distintas

- **WHEN** se intenta unificar dos personas con el mismo nombre y documentos válidos distintos
- **THEN** el comando se niega y no cambia nada

#### Scenario: Sugerencias

- **WHEN** se corre `--sugerir`
- **THEN** lista los grupos claros con el comando sugerido, los ambiguos y los homónimos, sin cambiar la base

### Requirement: Importación sin clientes duplicados

La importación del sistema anterior DEBE (MUST) limpiar la puntuación sobrante de los nombres y NO DEBE
crear un cliente desde una póliza cuando su tomador es una persona que ya está, aunque su documento
no coincida: lo reconoce por el nombre cuando es el de un único cliente y ese cliente no tiene
documento, uno de los documentos no es una cédula plausible (p. ej. el teléfono) o difieren por un
error de digitación. El documento de un cliente sin documento se completa sólo si todas sus pólizas
dan el mismo. En el listado, la fila del mismo cliente que el único otro de igual nombre (sin
documento, con el teléfono como documento, con el NIT en el nombre o con el NIT mal escrito) se une
a él. Empresas y dos personas con documentos válidos distintos nunca se unen por nombre. Cada caso
queda en el reporte, y una fila ya unificada sólo completa datos vacíos.

#### Scenario: Tomador sin documento en el listado

- **WHEN** el cliente del listado no tiene documento y sus dos pólizas traen su nombre con «- » delante y documentos con dos dígitos intercambiados
- **THEN** las dos pólizas quedan en ese cliente, con su nombre limpio y sin documento
- **AND** el reporte dice que sus pólizas traen documentos distintos

#### Scenario: Homónimos

- **WHEN** la póliza trae una persona con el mismo nombre de un cliente pero otro documento válido
- **THEN** se crea otro cliente y el reporte lo anota

#### Scenario: Re-importar después de unificar

- **WHEN** se vuelve a importar tras unificar dos registros
- **THEN** no se crea ningún cliente y el que se conserva mantiene su documento

### Requirement: Representante legal de la empresa

El sistema DEBE (MUST) permitir registrar, para un cliente Empresa o Consorcio, los datos de su
representante legal, todos opcionales: nombre completo, tipo de documento (cédula de ciudadanía por
omisión, cédula de extranjería o pasaporte), número de documento y fecha de nacimiento. Se DEBEN
pedir en una sección «Representante legal» del alta (también al retomar un borrador) y de la
edición, y DEBEN mostrarse en la ficha del cliente. El documento DEBE cumplir el formato de su tipo
(las mismas reglas del documento del cliente) y NO DEBE exigirse único. La fecha de nacimiento NO
DEBE ser futura y el representante DEBE ser mayor de edad (18 años). Si se escribe el documento o
la fecha, el nombre es obligatorio al crear o guardar el cliente (un borrador no lo exige). Un
cliente Persona NO DEBE (MUST NOT) mostrar ni guardar datos de representante legal. Los cambios de
estos datos DEBEN quedar en la actividad del cliente como los de cualquier otro campo.

#### Scenario: Crear una empresa con su representante legal

- **WHEN** el asesor crea un cliente Empresa con el nombre, la cédula y la fecha de nacimiento de su representante legal
- **THEN** el cliente se crea y su ficha muestra el bloque «Representante legal» con esos datos y la cédula con puntos

#### Scenario: Empresa sin representante

- **WHEN** el asesor crea un cliente Empresa sin llenar la sección del representante legal
- **THEN** el cliente se crea y la ficha indica que no tiene representante legal registrado

#### Scenario: Persona sin representante

- **WHEN** el asesor abre el alta o la edición de un cliente Persona
- **THEN** el formulario no muestra la sección «Representante legal»
- **AND** si la entrada trae datos de representante para una persona, el sistema no los guarda

#### Scenario: Representante menor de edad o con fecha futura

- **WHEN** la fecha de nacimiento del representante es futura o de alguien menor de 18 años
- **THEN** el sistema no guarda y lo indica en el campo de la fecha

#### Scenario: Documento del representante con formato no válido

- **WHEN** la cédula del representante tiene letras o menos de 5 dígitos
- **THEN** el sistema no guarda y lo indica en el campo del documento del representante

#### Scenario: Documento sin nombre

- **WHEN** se escribe el documento o la fecha del representante pero no su nombre y se crea el cliente
- **THEN** el sistema pide el nombre del representante legal

#### Scenario: Cambiar el representante queda en la actividad

- **WHEN** el asesor edita el nombre del representante legal de una empresa y guarda
- **THEN** la ficha muestra el nuevo nombre
- **AND** la actividad del cliente registra el cambio con el valor anterior y el nuevo
