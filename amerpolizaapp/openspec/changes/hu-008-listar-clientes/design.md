## Context

- El backend ya tiene `apps/core` (`ModeloAuditable`, `guardar`, `registrar_evento`,
  `requiere_rol`, `busqueda.normalizar/buscar`, formato único de errores). Este cambio crea
  `apps/clientes` con el patrón `models / schemas / services / api` de la skill
  `backend-django-ninja`. `"clientes"` ya figura en `ORDEN_APPS` del seed orquestador.
- Las pólizas todavía no existen (E4/E5): el conteo de pólizas por cliente no puede calcularse
  aún desde datos reales.
- Otro equipo construye HU-020 (`requiere_permiso`) en paralelo; aquí se usa `requiere_rol` con
  las tuplas de roles centralizadas en un solo archivo para migrarlas después.
- El proyecto opera hoy con **una sola agencia**: no hay modelo de agencia y el usuario no la
  lleva. "Los clientes de su agencia" son todos los clientes de la base; cuando exista la
  agencia, el filtro se agrega en un único punto (`services._base()`).

## Goals / Non-Goals

**Goals**
- Persistir el cliente con lo necesario para el listado y para las HU siguientes (009–011).
- Listado paginado del lado del servidor con búsqueda, filtros combinables y contadores.
- Dejar el conteo de pólizas como punto de extensión explícito, sin `N+1`.

**Non-Goals**
- Alta, ficha y edición de clientes (HU-009, HU-010, HU-011).
- La pestaña "Contactos" del prototipo y las acciones masivas (HU-024).
- Catálogo de ciudades (la ciudad es texto libre por ahora).

## Decisions

### D1 — Modelo `Cliente`

`apps.clientes.models.Cliente(ModeloAuditable)`:

| Campo | Tipo | Regla |
|---|---|---|
| `tipo` | `CharField` choices `Persona`, `Empresa`, `Consorcio` | obligatorio |
| `tipo_documento` | choices `C.C.`, `C.E.`, `NIT`, `Pasaporte` | obligatorio |
| `documento` | `CharField(20)` | presentado (`79.512.334`, `800.451.223-2`) |
| `documento_normalizado` | `CharField(20)` | sólo dígitos (o alfanumérico en minúscula para pasaporte); búsqueda y unicidad |
| `nombres`, `apellidos` | `CharField(80)` | persona natural |
| `razon_social` | `CharField(160)` | empresa y consorcio |
| `nombre` | `CharField(200)` | derivado: `nombres + apellidos` o `razon_social` |
| `nombre_normalizado` | `CharField(200)` | derivado (búsqueda) |
| `correo` | `EmailField` (opcional) | se guarda en minúsculas |
| `telefono` | `CharField(30)` | |
| `direccion` | `CharField(160)` | |
| `ciudad`, `ciudad_normalizada` | `CharField(80)` | texto libre por ahora |
| `estado` | choices `Prospecto`, `Cliente`, `Inactivo` | por defecto `Prospecto` |

Restricción `UniqueConstraint(tipo_documento, documento_normalizado)` cuando el documento no está
vacío. Índices en `estado` y `ciudad_normalizada`. Las columnas derivadas se rellenan en `save()`
(como `Sede`).

### D2 — Listado (`GET /api/clientes`)

Parámetros: `q`, `estado`, `tipo`, `ciudad`, `pagina` (desde 1), `tam` (25 por defecto, máximo
100). Respuesta `ClientePaginaOut`:

```json
{
  "resultados": [ClienteFilaOut],
  "total": 3,            // clientes que cumplen todos los filtros
  "total_agencia": 12,   // todos los clientes de la agencia (sin filtros)
  "pagina": 1, "tam": 25, "paginas": 1,
  "conteos": {"todos": 5, "Cliente": 3, "Prospecto": 1, "Inactivo": 1},
  "ciudades": ["Bogotá", "Duitama", …]
}
```

- **Búsqueda (CA-3)**: `q` normalizado contenido en `nombre_normalizado`, `correo` o
  `documento_normalizado`; además, si `q` trae dígitos, se compara la versión sólo-dígitos con el
  documento (`79.512` encuentra `79.512.334`). Usa `apps.core.busqueda.buscar`.
- **Filtros combinables (CA-4)**: `estado` y `tipo` exactos; `ciudad` por igualdad de texto
  normalizado (`duitama` = `Duitama`). Un valor desconocido de `estado`/`tipo` responde `422`.
- **Contadores de los chips** (decisión abierta 1): reflejan la búsqueda, el tipo y la ciudad
  aplicados, **pero no** el estado (si no, el chip activo dejaría a los demás en cero). Se
  calculan con una sola consulta agregada (`Count` con `filter=`).
- **Encabezado** (decisión abierta 3): "`total` de `total_agencia` clientes". Misma convención
  "X de Y" para pólizas cuando llegue HU-012.
- **Orden**: más recientes primero (`-creado_en`, `-id`), para que un alta aparezca arriba.
- **Ciudades** del selector (decisión abierta 2): las ciudades distintas registradas en los
  clientes, ordenadas. Cuando exista un catálogo de ciudades el selector pasa a leerlo de allí.

### D3 — Puntos de extensión para pólizas (RN-1)

En `apps/clientes/services.py`:

```python
def contar_polizas(cliente) -> int            # hoy 0
def anotar_conteo_polizas(queryset) -> QuerySet  # hoy annotate(polizas=Value(0))
```

El listado anota `polizas` con `anotar_conteo_polizas` en la misma consulta (sin `N+1`). Cuando
E4/E5 creen `Poliza`, ambas pasan a `Count`/`Subquery` sobre las pólizas donde el cliente es
tomador o asegurado; la firma no cambia, así que ni el API ni la pantalla se enteran. Las pruebas
sustituyen estas funciones con `monkeypatch` para fijar el contrato.

### D4 — Permisos (`apps/clientes/permisos.py`)

```python
ROLES_EDICION = (ADMINISTRADOR, ASESOR, RECEPCION)      # crear / editar (HU-009, HU-011)
ROLES_CAMBIO_ESTADO = (ADMINISTRADOR, ASESOR)           # cambiar estado (HU-011)
```

Consultar el listado lo puede cualquier usuario con sesión (lo exige el `auth` del API). Cuando
HU-020 entregue `requiere_permiso`, sólo cambia este archivo y los decoradores.

### D5 — RN-3 cliente inactivo

La fila de un cliente `Inactivo` se atenúa (`.prow.off`, opacidad). La exclusión del selector de
nuevas pólizas se deja como servicio `clientes_seleccionables()` (sin inactivos) y como filtro
`?seleccionables=true` del listado, para que E5 lo consuma.

### D6 — Frontend

- `app/src/api/clientes.ts`: tipos, `listarClientes(filtros, signal)`, `clasesDeTipo`,
  `claseDeEstado`, `iniciales` (cálculo del avatar, CA-7) y `puedeEditarClientes(rol)`.
- `ClientesListPage.tsx`: `useConsulta` con los filtros como dependencias; el estado de la URL
  (`?estado=`) inicializa el chip (lo usa HU-009 para volver al filtro Prospectos).
- `Chips` gana un `testId` opcional por chip (cambio aditivo).

## Reutilización visual

`.pagehd`, `.h1`, `.psub`, `.btn.btn-pri`, `.tabs`, `.toolbar`, `.tb-search`, `Chips`, `.sel`,
`.selctl`, `.card.tblwrap`, `.tbl`, `.prow`, `.ck`, `.cli-row`, `.cav` (+ `emp`/`con`), `.cli-nm`,
`.cli-doc`, `.tp` (+ `tp-per`/`tp-emp`/`tp-con`), `.pz-count`, `StatusBadge`, `.rowact`,
`.actbtn`, `.pager`, `.pgb`, `.empty`, `Modal`, `.ctype`. Una sola regla nueva: `.prow.off`.

`data-testid`: `cliente-buscador`, `chip-todos`, `chip-cliente`, `chip-prospecto`,
`chip-inactivo`, `cliente-filtro-tipo`, `cliente-filtro-ciudad`, `clientes-conteo`,
`cliente-fila`, `cliente-nombre`, `cliente-tipo`, `cliente-avatar`, `cliente-documento`,
`cliente-ciudad`, `cliente-polizas`, `cliente-estado`, `cliente-ver`, `clientes-vacio`,
`btn-limpiar-filtros`, `btn-crear-cliente`, `clientes-pagina-siguiente`.

## Risks / Trade-offs

- **Conteo de pólizas en cero** hasta E4/E5: la columna se ve, pero dice 0 en todos. Es
  explícito en el código y en este documento.
- **NIT de la semilla**: los NIT del prototipo anonimizado no cumplen el dígito de verificación;
  la semilla usa el mismo número base con el DV correcto (son ficticios igualmente).
- **Sin agencia**: si se agrega multi-agencia, la unicidad del documento pasa a ser por agencia.
