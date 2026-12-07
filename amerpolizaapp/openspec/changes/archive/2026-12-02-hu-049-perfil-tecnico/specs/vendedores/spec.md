## MODIFIED Requirements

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
