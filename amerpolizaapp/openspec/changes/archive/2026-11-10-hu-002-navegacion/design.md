## Context

- `AppShell` ya compone `Sidebar` + `Topbar` + `<Outlet/>` y `App.tsx` ya redirige `/` y `*` a
  `/dashboard` dentro de `RutaProtegida` (HU-001). Sin sesión, ambas llevan a `/login`, y eso lo
  fija `e2e/specs/hu-001-rutas-protegidas.spec.ts`: no se toca.
- `Sidebar` usa `NavLink` de React Router con la clase `.nav-item.active` de `global.css`;
  `NavLink` sin `end` ya marca activa la sección en sus rutas hijas.
- El pie de la barra lateral ya muestra nombre, rol e iniciales desde `useSesion()`. La barra
  superior muestra hoy la sede del usuario en la píldora `.orgpill`.
- La matriz de permisos es de HU-020 (épica E2). Aquí sólo se **consume**, pero CA-5 la necesita
  ya. `apps/core/permisos.py` (`requiere_rol`, `verificar_rol`) es la herramienta del backend para
  validar operaciones; esta HU no añade endpoints que proteger.

## Goals / Non-Goals

**Goals**

- Que el menú y el acceso a las secciones dependan de un único dato que llega del backend
  (`permisos`), para que HU-020 cambie la matriz sin tocar el frontend.
- Cálculo de ítems visibles como función pura, probable sin renderizar.
- Cero clases CSS nuevas.

**Non-Goals**

- Definir la matriz de permisos definitiva, permisos por acción (crear, editar, anular) o por
  subsección de Configuración: HU-020.
- Entidad `Agencia` o multi-agencia: un solo nombre configurable basta en E0.
- Rediseño del menú, navegación móvil o menú colapsable.

## Decisions

### D1 — Matriz PROVISIONAL de secciones en el backend (hasta HU-020)

`apps/usuarios/permisos.py` define las secciones (`dashboard`, `clientes`, `polizas`,
`configuracion`) y una matriz rol → secciones:

| Rol | Secciones |
|---|---|
| Administrador | `dashboard`, `clientes`, `polizas`, `configuracion` |
| Asesor comercial, Cobros, Recepción | `dashboard`, `clientes`, `polizas` |

Un rol desconocido no recibe ninguna sección (falla cerrado). La función
`secciones_de(usuario)` devuelve la lista en el orden del menú.

*Por qué en el backend y no en el frontend:* la regla RN-2 dice que el menú se arma con los
permisos del rol, y HU-020 los guardará en base de datos. Si la SPA dedujera las secciones del
nombre del rol, HU-020 tendría que cambiar el frontend. Con la lista ya calculada en `/me`, HU-020
sólo cambia el origen de `secciones_de`.

**Provisional**: HU-020 sustituye esta matriz por la configurable; el contrato (`permisos:
string[]` con nombres de sección) es el que debe conservar.

### D2 — Contrato de `/api/auth/me` y del login

`UsuarioOut` gana dos campos calculados (resolvers de Ninja, sin migración):

```json
{
  "nombre": "Laura Gómez",
  "correo": "laura.gomez@amerseguros.com",
  "rol": "Administrador",
  "sede": "Duitama",
  "estado": "Activo",
  "iniciales": "LG",
  "agencia": "AMER Seguros",
  "permisos": ["dashboard", "clientes", "polizas", "configuracion"]
}
```

`POST /api/auth/login` responde `{"usuario": <el mismo objeto>}`. Es aditivo: ningún cliente
existente se rompe.

### D3 — Nombre de la agencia por configuración

`settings.AGENCIA_NOMBRE = "AMER Seguros"`. *Alternativa descartada:* modelo `Agencia` propio; no
hay todavía más de una agencia ni pantalla para administrarla, y añadiría una migración sin uso.
Cuando llegue multi-agencia, `agencia` pasará a salir de la relación del usuario sin cambiar el
contrato.

### D4 — Menú declarativo y cálculo puro en el frontend

`app/src/components/layout/menu.ts` declara los grupos (Principal, Operación, Sistema) con sus
ítems (`seccion`, `ruta`, `etiqueta`, `testid`) y exporta `gruposVisibles(permisos)`, que filtra
ítems y descarta grupos vacíos conservando el orden. `Sidebar` sólo pinta lo que devuelve.
`data-testid`: `menu-dashboard`, `menu-clientes`, `menu-polizas`, `menu-configuracion` en cada
ítem; `side-usuario` en el pie (ya existía); `topbar-agencia` en el nombre de la agencia.

### D5 — Ruta directa sin permiso: pantalla "No tienes permiso", sin redirigir

`RutaConPermiso seccion="configuracion"` envuelve cada sección en `App.tsx`. Sin permiso pinta
`SinPermiso` dentro del `AppShell` (barra lateral y superior visibles): `.pagehd` + `.h1` y una
`.card` con `.empty` que dice "No tienes permiso" y un enlace `btn` a Inicio.

*Por qué no redirigir a `/dashboard`:* CA-5 dice que la ruta directa **responde** "No tienes
permiso"; redirigir en silencio confundiría a quien siguió un enlace. Además deja la URL intacta,
que es lo que se espera de un 403.

`dashboard` también va detrás de su permiso para que la regla sea uniforme, aunque hoy todos los
roles lo tienen.

### D6 — Barra superior: agencia y sede

La píldora `.orgpill` muestra el nombre de la agencia (`topbar-agencia`) y, a continuación, la sede
del usuario (`topbar-sede`, que HU-001 ya mostraba) separada por "·". Sin sede sólo se ve la
agencia. Sin clases nuevas.

## Risks / Trade-offs

- **La matriz provisional puede no coincidir con HU-020** → el contrato es la lista de secciones,
  no la matriz; cambiarla no toca el frontend ni las pruebas E2E salvo las de CA-5, que usan la
  cuenta de Asesor comercial.
- **Ocultar no protege** → los endpoints de Configuración (de otras HU) siguen validando con
  `requiere_rol`; esta HU sólo resuelve la interfaz.
- **Permisos que cambian con la sesión abierta** → `RutaProtegida` ya revalida `/me` al cambiar de
  ruta y al volver a la pestaña, así que el menú se actualiza en la siguiente navegación.
