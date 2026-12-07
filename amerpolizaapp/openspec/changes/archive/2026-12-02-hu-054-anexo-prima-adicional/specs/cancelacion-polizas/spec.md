## MODIFIED Requirements

### Requirement: Devolución de prima a prorrata

Al cancelar, el diálogo DEBE (MUST) mostrar la devolución sugerida para la fecha elegida, calculada
por el backend por días: días de vigencia, días causados (del inicio a la fecha), días no causados,
prima neta no causada, IVA correspondiente y total a devolver = prima con IVA × días no causados /
días de vigencia, redondeado al centavo. Si la póliza tiene anexos con prima, la prima inicial se
prorratea sobre la vigencia de la póliza y la de cada anexo sobre su propio periodo (de su inicio
al fin de la vigencia), y la devolución es la suma (nunca negativa). Los gastos de expedición NO
DEBEN devolverse. El valor a registrar DEBE poder editarse (entre $ 0 y el total de la póliza;
vacío = el sugerido) y DEBE guardarse con la cancelación junto al sugerido, mostrarse en el detalle
y en el historial. El ajuste de comisión de la agencia (comisión × no causados / vigencia, con la
misma regla para los anexos) DEBE calcularse y guardarse siempre, pero sólo mostrarse y poder
editarse con `comisiones.ver` (entre $ 0 y la comisión); no afecta todavía las comisiones por
cobrar.

#### Scenario: Devolución sugerida y registrada

- **WHEN** se cancela hoy una póliza de 330 días de vigencia que empezó hace 30 días y se registra otra devolución
- **THEN** el diálogo muestra 330 días, 30 causados, 300 no causados, la prima neta y el IVA no causados y el total sugerido
- **AND** el detalle y el historial muestran la devolución registrada, y el ajuste de comisión sólo a quien tiene `comisiones.ver`

#### Scenario: Ejemplo de AMER

- **WHEN** una póliza de 365 días se cancela a los 200 días
- **THEN** la devolución sugerida es la prima con IVA de los 165 días no causados

#### Scenario: Póliza con un anexo

- **WHEN** una póliza con un anexo que empezó a mitad de la vigencia se cancela
- **THEN** la devolución sugerida suma la prima inicial no causada sobre la vigencia y la del anexo no causada sobre su propio periodo
