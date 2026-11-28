# bandeja-atencion Specification

## Purpose
Define la bandeja "Requiere tu atención" del tablero: qué pendientes muestra a cada perfil, en qué
orden, con qué color y a qué acción lleva cada uno.

## Requirements

### Requirement: Composición de la bandeja

El tablero DEBE (MUST) mostrar la bandeja "Requiere tu atención" con las pólizas de la cartera del
usuario que necesitan gestión: vencidas (`estado = Vigente` y fecha fin anterior a hoy), por vencer
(fecha fin entre hoy y 30 días, la misma regla del listado) y, cuando existan sus módulos,
renovaciones en curso y cobros pendientes. Cada fila DEBE mostrar el cliente, el detalle (número,
ramo y días), el tipo y un botón de acción. El orden DEBE ser: vencidas primero (las más antiguas
arriba), luego por vencer (menos días arriba), luego renovaciones y cobros. La bandeja DEBE mostrar
como máximo 10 elementos.

#### Scenario: Apertura del tablero con pendientes

- **WHEN** el asesor abre el tablero y su cartera tiene pólizas vencidas y por vencer
- **THEN** la bandeja lista primero las vencidas, de la más antigua a la más reciente, y después las por vencer, de menos a más días
- **AND** cada fila muestra cliente, número, ramo, días, tipo y acción

#### Scenario: Más de diez pendientes

- **WHEN** la cartera tiene más de diez pólizas vencidas o por vencer
- **THEN** la bandeja muestra sólo las diez más urgentes y el resto se consulta con "Ver todo"

### Requirement: Semáforo por urgencia

Cada tipo DEBE (MUST) mostrarse con el color de su urgencia, tomado de los tokens del diseño: vencida
en rojo (`--red`), por vencer en ámbar (`--amb`), renovación en verde azulado (`--teal`).

#### Scenario: Elemento vencido, por vencer y de renovación

- **WHEN** la bandeja muestra un elemento vencido, uno por vencer y uno de renovación
- **THEN** el vencido se ve en rojo, el por vencer en ámbar y el de renovación en verde azulado

### Requirement: Acción directa

Cada fila DEBE (MUST) llevar a la acción que la resuelve. "Renovar" aparece cuando la póliza es
renovable y el usuario puede editarla (HU-020); abre la póliza para renovarla. Si no aplica, la
fila ofrece "Contactar" (por vencer: abre el cliente) o "Gestionar" (vencida: abre la póliza). Una
póliza renovada (`estado = Renovada`) DEBE salir de la bandeja inmediatamente.

#### Scenario: "Renovar" sobre un elemento

- **WHEN** el asesor presiona "Renovar" en un elemento de la bandeja
- **THEN** el sistema abre esa póliza con su acción de renovar disponible
- **AND** cuando la póliza queda renovada, deja de aparecer en la bandeja

### Requirement: Bandeja vacía

Cuando no hay pendientes, la bandeja DEBE (MUST) mostrar "No tienes pendientes por ahora" en
lugar de una lista vacía.

#### Scenario: No hay pendientes

- **WHEN** la cartera del usuario no tiene pólizas vencidas ni por vencer
- **THEN** la bandeja muestra "No tienes pendientes por ahora"

### Requirement: Alcance por rol

La bandeja DEBE (MUST) usar la misma cartera que los indicadores: el asesor comercial ve sólo sus
pólizas; el administrador, toda la agencia.

#### Scenario: Asesor frente a administrador

- **WHEN** un asesor y la administradora abren el tablero
- **THEN** la bandeja del asesor muestra sólo sus pólizas
- **AND** la de la administradora incluye pólizas de otros asesores

### Requirement: Ver todo

"Ver todo" DEBE (MUST) llevar al listado de pólizas con el chip del tipo correspondiente aplicado:
el del primer tipo que no cupo completo en la bandeja o, si todo cupo, el del tipo más urgente
presente (`?estado=vencida` o `?estado=por_vencer`).

#### Scenario: Navegación al listado con el filtro aplicado

- **WHEN** el usuario presiona "Ver todo"
- **THEN** el sistema abre `/polizas` con el chip correspondiente ya aplicado
