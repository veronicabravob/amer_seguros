## ADDED Requirements

### Requirement: Cuenta enlazada en el listado de vendedores

El listado de vendedores DEBE (MUST) mostrar, para cada vendedor, el nombre de la cuenta de usuario
enlazada o «Sin cuenta». El API DEBE permitir listar sólo los vendedores con o sin cuenta enlazada.

#### Scenario: Vendedor con y sin cuenta

- **WHEN** el Administrador abre el listado de vendedores
- **THEN** el vendedor enlazado muestra el nombre de su cuenta en la columna «Cuenta» y uno sin enlace muestra «Sin cuenta»
