## Context

- HU-002 entrega `permisos` (secciones) en `/api/auth/me` desde una matriz provisional en
  `apps/usuarios/permisos.py`; la SPA arma el menú y protege rutas con esa lista.
- Los routers de catálogos (HU-004 a HU-007) y de usuarios (HU-019) protegen la escritura con
  `requiere_rol(ADMIN)` endpoint por endpoint; las lecturas sólo exigen sesión.
- `apps.core.services.registrar_evento` y `Bitacora` existen desde E0.
- Pólizas, clientes y cobros todavía son pantallas sobre datos de ejemplo: no hay endpoints.

## Goals / Non-Goals

**Goals**
- Una sola matriz de acciones por perfil en el backend, reutilizada por todos los routers.
- 403 coherente y auditado en cada denegación del API.
- `/me` con las acciones, para que la interfaz oculte lo que el perfil no puede hacer.
- Comisiones invisibles para quien no sea Administrador.

**Non-Goals**
- Roles o permisos configurables desde la interfaz.
- Alcance por sede (decisión abierta 3 del brief: queda pendiente para el producto).
- Auditoría de las acciones permitidas (sólo las denegadas).

## Decisions

### D1 — Granularidad: módulo × acción

Decisión abierta 1 del brief: permisos por módulo, con nombre `"<modulo>.<accion>"`. Matriz
definitiva (✓ = todas, ◐ = sólo las propias, — = no):

| Acción | Administrador | Asesor comercial | Cobros | Recepción |
|---|---|---|---|---|
| `dashboard.ver` | ✓ | ✓ | ✓ | ✓ |
| `clientes.ver` | ✓ | ✓ | ✓ | ✓ |
| `clientes.crear` | ✓ | ✓ | — | ✓ |
| `clientes.editar` | ✓ | ✓ | — | — |
| `polizas.ver` | ✓ | ✓ | ✓ | ✓ |
| `polizas.crear` | ✓ | ✓ | — | — |
| `polizas.editar` | ✓ | ◐ | — | — |
| `cobros.ver` | ✓ | — | ✓ | — |
| `cobros.registrar` | ✓ | — | ✓ | — |
| `comisiones.ver` | ✓ | — | — | — |
| `configuracion.ver` | ✓ | — | — | — |
| `aseguradoras.ver`, `ramos.ver`, `sedes.ver`, `parametros.ver` | ✓ | ✓ | ✓ | ✓ |
| `aseguradoras.gestionar`, `ramos.gestionar`, `sedes.gestionar`, `parametros.gestionar` | ✓ | — | — | — |
| `usuarios.ver`, `usuarios.gestionar` | ✓ | — | — | — |

- Los catálogos se **leen** con cualquier perfil porque alimentan los selectores de pólizas y
  clientes; sólo se **gestionan** desde Configuración.
- Cobros conserva `clientes.ver` (la matriz provisional ya se lo daba y necesita los datos de
  contacto del tomador para cobrar); la HU no lo prohíbe.
- La matriz falla cerrada: un rol o una acción desconocidos no tienen permiso. Declarar una
  acción inexistente en `requiere_permiso` es un error al importar el módulo, no en tiempo de
  petición.

### D2 — "Sus pólizas" (CA-2)

Decisión abierta 2: el vínculo es el **asesor asignado a la póliza**. El alcance `propias` se
verifica con `verificar_permiso(usuario, "polizas.editar", propietario_id=poliza.asesor_id)`.
Como todavía no existe el modelo de póliza, aquí se entrega y prueba la función; HU-013/HU-014 la
usan al editar. El decorador sólo exige que el perfil tenga la acción con algún alcance.

### D3 — Secciones derivadas de las acciones

`permisos` (secciones de HU-002) = las secciones `S` del menú con `S.ver` en las acciones del rol,
en el orden del menú. El contrato de HU-002 no cambia; desaparece la matriz provisional.

### D4 — `requiere_permiso` y auditoría (RN-3)

`requiere_permiso("modulo.accion")` envuelve el endpoint (debajo del decorador de ruta). Sin
sesión: 401 sin auditoría (no hay a quién atribuir). Con sesión y sin permiso: se escribe en
`Bitacora` un evento `acceso_denegado` con `entidad = "control_acceso"`, `entidad_id` = la
acción, y en `datos` el rol, el método y la ruta; luego responde `403 sin_permiso`. El evento se
escribe fuera de cualquier transacción de la vista, así que no se pierde con el error. Decisión
abierta 4: la auditoría vive en el modelo `Bitacora` de `core`.

La ruta de la SPA sin permiso (`RutaConPermiso`) no consulta el API, por eso no se audita: lo
que se protege y se audita es el API (RN-1).

`requiere_rol` se conserva para compatibilidad, pero ningún router lo usa ya.

### D5 — Comisiones ocultas (RN-2)

`ComisionOut.pct` y `gastos_defecto` se resuelven con el usuario de la petición: sin
`comisiones.ver` salen `null`. Se conserva la aseguradora (la necesita el flujo de pólizas). En
la interfaz se **ocultan** (no se muestran vacíos) la fila "Comisión" del detalle de póliza, el
campo "% Comisión" y la fila "Comisión agencia" del alta de póliza.

### D6 — Interfaz

`/me` trae `acciones`. `puede(acciones, accion)` (función pura) y `usePuede()` (hook sobre la
sesión) deciden qué botones se muestran: "Crear póliza" (tablero, listado, detalle de cliente),
"Crear cliente", "Editar" y "Renovar" póliza. `RutaConPermiso` admite `accion` además de
`seccion`, y las rutas `/polizas/nueva` y `/clientes/nuevo` la usan. Las pantallas de
Configuración no cambian: toda la sección exige `configuracion.ver`, que sólo tiene el
Administrador, y él tiene todas sus acciones. El mensaje pasa a "No tienes permiso para esta
sección." (CA-5).

## Risks / Trade-offs

- [`polizas.editar` ◐ sin modelo de póliza] → la regla queda implementada y probada en
  `verificar_permiso`, pero la aplican HU-013/HU-014.
- [Bitácora crece con denegaciones repetidas] → aceptable en el volumen de una agencia; un
  filtro o purga llegará con HU-029/HU-030 si hace falta.
