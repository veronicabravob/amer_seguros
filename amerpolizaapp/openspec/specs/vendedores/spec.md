# vendedores Specification

## Purpose
Define cómo se registran y gestionan los vendedores (asesores y agencias asociadas) con su esquema
de comisión: documento según el tipo de persona, base de cálculo, retenciones, porcentajes por año
de vigencia y estado activo o inactivo, que consumen la emisión, la comisión de la póliza y la
renovación.

## Requirements

### Requirement: Registro de vendedor natural

Los perfiles con `vendedores.gestionar` (Administrador, Cobros y Técnico, HU-049) DEBEN (MUST) poder
registrar un vendedor con nombre, tipo de persona, documento, contacto, cuenta bancaria, sede
obligatoria y esquema de comisión (porcentaje, base de cálculo, IVA, retención y retención de ICA).
Al guardarlo, el vendedor DEBE aparecer en el listado con su porcentaje, su base de cálculo, su
retención, su tipo de persona, la marca "es agencia" y su sede. Los porcentajes DEBEN estar entre 0
y 100 con dos decimales. El porcentaje de comisión, su base y los porcentajes por año son dato de
comisiones: sólo quien tiene `comisiones.ver` los ve y los cambia; para los demás el API los entrega
en `null`, el formulario y el listado no los muestran, al editar se conservan y un vendedor nuevo
queda con 0 % sobre la prima neta.

#### Scenario: Alta con documento, sede y porcentaje válidos

- **WHEN** el administrador guarda un vendedor Natural con nombre, cédula, sede Tunja y 10 % de comisión
- **THEN** el vendedor aparece en la pestaña Activos del listado con "10%", "Prima neta" y "Tunja"

#### Scenario: Alta por un perfil sin comisiones

- **WHEN** un usuario Técnico guarda un vendedor Natural con nombre, cédula y sede
- **THEN** el formulario no le pidió el porcentaje de comisión y el vendedor queda con 0 % sobre la prima neta

### Requirement: Documento único

El sistema DEBE (MUST) rechazar el guardado de un vendedor cuyo documento ya está registrado en
otro vendedor, comparando sólo letras y dígitos, con el mensaje "Ya existe un vendedor con este
documento" junto al campo.

#### Scenario: Documento ya registrado

- **WHEN** el administrador captura un documento que ya tiene otro vendedor y guarda
- **THEN** el sistema rechaza el guardado y muestra "Ya existe un vendedor con este documento"

### Requirement: Vendedor persona jurídica

Cuando el tipo de persona es Jurídica, el documento DEBE (MUST) ser un NIT válido (formato
`NNN.NNN.NNN-D` y dígito de verificación) y la marca "Es agencia" DEBE quedar disponible. Una
persona Natural NO DEBE poder marcarse como agencia ni registrarse con NIT.

#### Scenario: Tipo Jurídica valida NIT y habilita "Es agencia"

- **WHEN** el administrador elige el tipo Jurídica
- **THEN** el tipo de documento pasa a NIT, la marca "Es agencia" se habilita y un NIT con dígito de verificación errado se rechaza

### Requirement: Base de cálculo de la comisión

El esquema DEBE (MUST) declarar sobre qué se calcula la comisión del vendedor: "Prima neta",
"Comisión agencia con deducciones" o "Comisión agencia sin deducciones". El listado DEBE mostrar la
base elegida y las pólizas asignadas DEBEN liquidarse sobre ella (HU-018).

#### Scenario: Selección de "Prima neta"

- **WHEN** el administrador elige "calcular comisión sobre: Prima neta" y guarda
- **THEN** el vendedor queda con base "Prima neta" y así se muestra en el listado

### Requirement: Comisiones diferenciadas por año

Con "comisiones diferentes por año" activo, el administrador DEBE (MUST) poder definir un
porcentaje por año de vigencia (1 la emisión original, 2 la primera renovación…). El porcentaje que
aplica a un año es el del mayor año definido que no lo supere; antes del primero definido, o sin la
marca, aplica el porcentaje general. Con la marca activa debe haber al menos un año y sin repetir.

#### Scenario: Porcentaje distinto por año de vigencia

- **WHEN** el administrador activa "comisiones diferentes por año", define 12 % para el año 1 y 8 % para el año 2 y guarda
- **THEN** al volver a abrir el vendedor ve los dos años con sus porcentajes

### Requirement: Búsqueda del listado

El listado DEBE (MUST) filtrarse por nombre o por documento, sin distinguir mayúsculas ni acentos
y sin importar puntos ni guiones del documento.

#### Scenario: Texto de nombre o cédula

- **WHEN** el administrador escribe parte del nombre o del documento de un vendedor en el buscador
- **THEN** el listado muestra sólo los vendedores que coinciden por cualquiera de los dos campos

### Requirement: Vendedores inactivos

Un vendedor DEBE (MUST) poder desactivarse y reactivarse. Un vendedor inactivo aparece en la
pestaña Inactivos, no se ofrece en el asistente de emisión y no puede asignarse a pólizas nuevas;
sus pólizas existentes no cambian.

#### Scenario: Desactivar un vendedor

- **WHEN** el administrador desactiva un vendedor
- **THEN** el vendedor pasa a la pestaña Inactivos y ya no aparece entre los vendedores del paso 4 del asistente

### Requirement: Cuenta enlazada en el listado de vendedores

El listado de vendedores DEBE (MUST) mostrar, para cada vendedor, el nombre de la cuenta de usuario
enlazada o «Sin cuenta». El API DEBE permitir listar sólo los vendedores con o sin cuenta enlazada.

#### Scenario: Vendedor con y sin cuenta

- **WHEN** el Administrador abre el listado de vendedores
- **THEN** el vendedor enlazado muestra el nombre de su cuenta en la columna «Cuenta» y uno sin enlace muestra «Sin cuenta»
