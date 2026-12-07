# HU-020 — Control de acceso por rol

|  |  |
|---|---|
| **Épica** | E5 — Usuarios y permisos |
| **Prioridad** | Must |
| **Depende de** | HU-019 |

## Historia

**Como** administrador
**quiero** que cada perfil vea y haga sólo lo que le corresponde
**para** proteger la configuración y los datos sensibles de la agencia.

## Criterios de aceptación

### CA-1 — Administrador
**CUANDO** ingresa un usuario con perfil Administrador
**ENTONCES** ve y opera todos los módulos, incluida Configuración.

### CA-2 — Asesor comercial
**CUANDO** ingresa un asesor comercial
**ENTONCES** ve Inicio, Clientes y Pólizas, no ve Configuración, y sólo puede editar las pólizas donde figura como asesor.

> **HU-049 (02-dic):** el asesor comercial pasa a sólo consultar (no crea ni edita clientes ni
> pólizas). Ver la matriz vigente en [HU-049](HU-049-perfil-tecnico.md).

### CA-3 — Cobros
**CUANDO** ingresa un usuario de Cobros
**ENTONCES** ve pólizas y bitácora de cobro en modo lectura y puede registrar gestiones de cobro, sin crear ni editar pólizas.

> **HU-049 (02-dic):** Cobros crea y edita clientes y pólizas, cancela, anula recibos y
> gestiona vendedores.

### CA-4 — Recepción (hoy Técnico)
**CUANDO** ingresa un usuario de Recepción
**ENTONCES** puede crear y consultar clientes, y consultar pólizas, sin ver valores de comisión.

> **HU-049 (02-dic):** Recepción se llama ahora **Técnico** y además edita clientes, opera
> pólizas, registra pagos y gestiona los catálogos de pólizas y los vendedores.

### CA-5 — Acceso directo denegado
**CUANDO** un usuario sin permiso abre una ruta protegida o llama a su endpoint
**ENTONCES** la interfaz muestra "No tienes permiso para esta sección" y la API responde 403.

## Reglas de negocio

- RN-1 — Los permisos se validan en el backend; ocultar el menú no es control de acceso.
- RN-2 — Los valores de comisión sólo son visibles para Administrador.
- RN-3 — Todo intento denegado queda registrado en auditoría.

## Datos y API (Django Ninja)

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/auth/me` | Devuelve rol y matriz de permisos |

La matriz vigente (perfiles Administrador, Asesor comercial, Cobros y Técnico) está en
[HU-049](HU-049-perfil-tecnico.md) y en `api/apps/usuarios/permisos.py`.

## Hecho cuando

- [ ] Unitarias de la matriz de permisos por endpoint y rol.
- [ ] E2E `e2e/hu-020-roles-permisos.spec.ts`: un caso por rol, verificando menú y respuesta 403.
