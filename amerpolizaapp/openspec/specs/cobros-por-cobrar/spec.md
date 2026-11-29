# cobros-por-cobrar Specification

## Purpose
Define la sección Cobros del menú y su listado Por cobrar: las cuotas con saldo de todas las
pólizas no canceladas, con búsqueda, filtros, contadores, totales y acceso a la póliza.

## Requirements

### Requirement: Listado de cuotas por cobrar

La página Cobros → Por cobrar DEBE (MUST) listar, a quien tiene `cobros.ver`, las cuotas con
saldo de las pólizas no canceladas, de la que vence primero a la última, con: cuota ("n/N"),
póliza y ramo, cliente y documento, aseguradora, vencimiento, valor, saldo, estado y días de mora.
DEBE paginar de a 25, mostrar el total de cuotas, el saldo y el saldo vencido del filtro, y llevar
a la cartera de la póliza al pulsar una fila. DEBE verse sin desplazamiento horizontal desde
1280 px de ancho. Sin `cobros.ver` la página responde "No tienes permiso para esta sección" y el
API `403`.

#### Scenario: Apertura de Por cobrar

- **WHEN** un usuario de Cobros abre Cobros → Por cobrar
- **THEN** ve las cuotas con saldo ordenadas por vencimiento, con sus columnas y los totales
- **AND** al pulsar una fila abre la cartera de esa póliza

### Requirement: Búsqueda y filtros

El listado DEBE (MUST) permitir buscar por número de póliza, tomador o asegurado (nombre o
documento) y aseguradora, y filtrar por aseguradora, vendedor, estado (Vencidas, Parciales,
Pendientes) y rango de vencimiento. Los filtros se combinan; los contadores por estado reflejan
los demás filtros y cambiar un filtro vuelve a la primera página.

#### Scenario: Cuotas vencidas de una aseguradora

- **WHEN** el usuario elige el chip "Vencidas" y una aseguradora
- **THEN** sólo ve cuotas vencidas de esa aseguradora, cada una con sus días de mora
- **AND** los contadores de los demás estados se calculan con la misma aseguradora
