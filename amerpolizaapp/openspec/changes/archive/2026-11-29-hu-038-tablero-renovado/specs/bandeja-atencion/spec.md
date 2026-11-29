## MODIFIED Requirements

### Requirement: Composición de la bandeja

El tablero DEBE (MUST) mostrar el resumen «Para hoy» con los pendientes de la cartera del usuario
como conteos, no como una lista de pólizas:

- **Pólizas vencidas sin renovar**: `estado = Vigente` y fecha fin anterior a hoy.
- **Pólizas por vencer en 30 días**: fecha fin entre hoy y 30 días (la misma regla del listado).
- **Cuotas vencidas**, con su saldo: sólo para quien registra cobros.
- **Compromisos de cobro de hoy**: pólizas vigentes con saldo cuyo próximo contacto de cobro ya
  llegó; sólo para quien ve cobros. Se listan como máximo tres (número, cliente y saldo), de la
  fecha comprometida más antigua a la más reciente, con el total.

El resumen NO DEBE crecer con el número de pólizas.

#### Scenario: Apertura del tablero con pendientes

- **WHEN** el asesor abre el tablero y su cartera tiene pólizas vencidas y por vencer
- **THEN** «Para hoy» muestra cuántas están vencidas sin renovar y cuántas vencen en 30 días, sin listarlas

#### Scenario: Más de diez pendientes

- **WHEN** la cartera tiene más de diez pólizas vencidas o por vencer
- **THEN** «Para hoy» muestra sólo los conteos, del mismo tamaño que con una sola póliza, y el detalle se consulta en el listado

#### Scenario: Más de tres compromisos de cobro

- **WHEN** quien ve cobros tiene cinco compromisos de cobro para hoy
- **THEN** «Para hoy» muestra los tres más antiguos y dice que hay 5 en total

### Requirement: Semáforo por urgencia

Cada conteo DEBE (MUST) llevar el color de su urgencia, tomado de los tokens del diseño, junto a
su texto: vencidas y cuotas vencidas en rojo (`--red`), por vencer y compromisos de cobro en ámbar
(`--amb`). Un conteo en cero se muestra atenuado.

#### Scenario: Elemento vencido, por vencer y de renovación

- **WHEN** «Para hoy» muestra pólizas vencidas y por vencer
- **THEN** el conteo de vencidas lleva el punto rojo y el de por vencer el ámbar

### Requirement: Acción directa

Cada conteo DEBE (MUST) llevar al listado que lo resuelve con el filtro aplicado: vencidas a
`/polizas?estado=vencida`, por vencer a `/polizas?estado=por_vencer` y cuotas vencidas a
`/cobros?estado=vencida`. Cada compromiso de cobro DEBE abrir la pestaña «Cartera y cobro» de su
póliza. Una póliza renovada (`estado = Renovada`) DEBE salir de los conteos inmediatamente.

#### Scenario: Del conteo al listado filtrado

- **WHEN** el usuario presiona el conteo de pólizas por vencer
- **THEN** el sistema abre `/polizas` con el chip «Por vencer» aplicado

#### Scenario: "Renovar" sobre un elemento

- **WHEN** una de las pólizas por vencer de la cartera queda renovada
- **THEN** el conteo de «Vencen en 30 días» baja en uno

### Requirement: Bandeja vacía

Cuando no hay pendientes, «Para hoy» DEBE (MUST) mostrar "No tienes pendientes por ahora" en
lugar de conteos en cero.

#### Scenario: No hay pendientes

- **WHEN** la cartera del usuario no tiene pólizas vencidas ni por vencer ni cobros pendientes
- **THEN** «Para hoy» muestra "No tienes pendientes por ahora"

### Requirement: Alcance por rol

«Para hoy» DEBE (MUST) usar la misma cartera que los indicadores: el asesor comercial ve sólo sus
pólizas; el administrador, toda la agencia.

#### Scenario: Asesor frente a administrador

- **WHEN** un asesor y la administradora abren el tablero
- **THEN** los conteos del asesor consideran sólo sus pólizas
- **AND** los de la administradora incluyen pólizas de otros asesores

## REMOVED Requirements

### Requirement: Ver todo

**Reason**: Cada conteo de «Para hoy» lleva directamente a su listado filtrado; ya no hay una lista
recortada que necesite "Ver todo".
**Migration**: Usar el enlace de cada conteo (`/polizas?estado=vencida`,
`/polizas?estado=por_vencer`, `/cobros?estado=vencida`).
