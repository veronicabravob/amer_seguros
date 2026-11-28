## Context

- El backend ya tiene `apps/core` (`ModeloAuditable`, `guardar`, `registrar_evento`,
  `requiere_rol`, formato único de errores) y `apps/usuarios` (HU-001). Este cambio crea la app
  `apps/sedes` siguiendo el patrón `models / schemas / services / api` de la skill
  `backend-django-ninja`.
- `Usuario.sede` es hoy **texto** (`CharField(max_length=80)`) con el nombre de la sede. HU-019 lo
  convertirá en llave foránea. Otro equipo trabaja en `apps/usuarios`: este cambio **no** toca ese
  modelo.
- La pantalla `config/SedesPage.tsx` ya existe (tabla, etiqueta PRINCIPAL, modal "Crear sede"); se
  conecta al API sin inventar diseño.

## Goals / Non-Goals

**Goals**
- Persistir las sedes con la invariante RN-1 garantizada por el servicio.
- Conteo de usuarios calculado (RN-3) y borrado protegido (CA-4).
- Dejar un helper de búsqueda sin mayúsculas ni acentos reutilizable por HU-006 y siguientes.

**Non-Goals**
- Asignar usuarios o vendedores a sedes (HU-019, HU-017).
- Filtros o reportes por sede en pólizas y tablero.
- Horarios, zonas o jerarquía entre sedes.

## Decisions

### D1 — Modelo `Sede`

`apps.sedes.models.Sede(ModeloAuditable)`:

| Campo | Tipo | Regla |
|---|---|---|
| `nombre` | `CharField(80)` | obligatorio; se guarda sin espacios sobrantes |
| `nombre_normalizado` | `CharField(80, unique=True)` | derivado (D4); garantiza RN-2 en la base |
| `correo` | `EmailField` | obligatorio, formato válido (CA-3) |
| `telefono` | `CharField(30)` | obligatorio, como en el prototipo |
| `direccion` | `CharField(160)` | obligatoria |
| `ciudad` | `CharField(80)` | obligatoria (decisión abierta 2 del brief) |
| `ciudad_normalizada` | `CharField(80)` | derivado, para la búsqueda |
| `es_principal` | `BooleanField` | RN-1 |

Más una `UniqueConstraint(fields=["es_principal"], condition=Q(es_principal=True))`: la base
rechaza dos principales aunque falle el servicio (funciona en SQLite y PostgreSQL).

*Ciudad separada de la dirección* (decisión abierta 2): CA-5 busca por ciudad y buscar dentro del
texto libre de la dirección daría coincidencias falsas (un nombre de calle). El modal gana un campo
"Ciudad" con las mismas clases (`.field`, `.lbl`, `.inp`).

### D2 — Invariante de sede principal única (RN-1)

Todo vive en `services.py`, dentro de `transaction.atomic()`:

- **Alta**: si no existe ninguna sede, la nueva queda principal aunque no se haya marcado
  (decisión abierta 1). Si se marca principal y ya había otra, la anterior se desmarca *antes* de
  guardar la nueva.
- **Edición** (`PUT`): `es_principal=True` traslada la marca; `es_principal=False` sobre la sede
  principal responde `409 sede_principal_requerida` ("Marca otra sede como principal antes de
  desmarcar ésta"). Así nunca quedan cero principales.
- **`PATCH /principal`**: atajo idempotente de "marcar como principal".
- **Borrado** de la sede principal mientras existan otras: `409 sede_principal`. Si es la única
  sede, se permite (con cero sedes la invariante no aplica).

### D3 — Conteo de usuarios mientras `Usuario.sede` es texto (RN-3, CA-4)

`services.contar_usuarios(sede) -> int` cuenta `Usuario.objects.filter(sede__iexact=sede.nombre)`
y el listado lo anota en una sola consulta con una subconsulta (`Subquery` + `Count`) para no
hacer N+1. Nada se almacena.

- **Renombrar** una sede actualiza también el texto `Usuario.sede` de sus usuarios (un
  `UPDATE` sobre `usuarios_usuario`, sin tocar el modelo), para que el conteo no se pierda.
- **Borrado protegido**: con `contar_usuarios(sede) > 0` el borrado responde
  `409 sede_con_usuarios` con el mensaje "La sede tiene N usuario(s) asignado(s): reasígnalos
  antes de eliminarla".
- **Deuda declarada para HU-019**: cuando `Usuario.sede` pase a `ForeignKey(Sede)`, la migración
  de datos convertirá el texto en la llave (por nombre, sin distinguir mayúsculas), y
  `contar_usuarios` pasará a `sede.usuarios.count()` con `on_delete=PROTECT`. La firma pública de
  `contar_usuarios` no cambia, así que el API y la pantalla no se enteran.

### D4 — Búsqueda sin mayúsculas ni acentos: `apps/core/busqueda.py`

Se guarda una **columna normalizada** junto al texto original, en lugar de depender de `unaccent`
(sólo PostgreSQL) o de filtrar en Python (no pagina). Firma:

```python
def normalizar(texto: str | None) -> str:
    """Minúsculas, sin acentos (NFKD sin marcas combinantes) y con los espacios colapsados."""

def buscar(queryset: QuerySet, texto: str | None, *campos: str) -> QuerySet:
    """Filtra `queryset` por `normalizar(texto)` contenido en cualquiera de `campos`.

    `campos` son columnas que ya guardan texto normalizado (p. ej. `nombre_normalizado`).
    Con `texto` vacío devuelve el queryset sin filtrar.
    """
```

Como ambos lados están normalizados, el filtro es un `__contains` simple que se comporta igual en
SQLite y PostgreSQL. Los modelos rellenan sus columnas normalizadas en `save()`.

*Consecuencia*: la unicidad del nombre (RN-2) también ignora acentos ("Bogotá" y "Bogota" son la
misma sede). Es la lectura más segura para un catálogo pequeño y se deja anotada para revisión.

### D5 — API

| Método | Ruta | Rol | Respuesta |
|---|---|---|---|
| GET | `/api/sedes?q=` | cualquiera con sesión | `200 [SedeOut]` ordenadas: principal primero, luego por nombre |
| POST | `/api/sedes` | Administrador | `201 SedeOut` · `409` nombre duplicado · `422` formato |
| PUT | `/api/sedes/{id}` | Administrador | `200 SedeOut` · `404` · `409` · `422` |
| PATCH | `/api/sedes/{id}/principal` | Administrador | `200 SedeOut` |
| DELETE | `/api/sedes/{id}` | Administrador | `204` · `409 sede_con_usuarios` / `sede_principal` |

`SedeIn = {nombre, correo, telefono, direccion, ciudad, es_principal=false}`;
`SedeOut = SedeIn + {id, usuarios, creado_en}`. Nombre duplicado → `409 nombre_duplicado` con
`campo="nombre"`; correo con formato inválido → `422 entrada_invalida` con `campo="correo"`
(lo produce `full_clean()` vía `guardar`). Cada escritura deja un evento en la bitácora.

*Borrado real y no inactivación* (decisión abierta 3): una sede sin usuarios no tiene historia
que conservar todavía. Cuando HU-017/HU-019 la relacionen, el `PROTECT` de la llave foránea
mantendrá la misma regla.

### D6 — Frontend

- `app/src/api/sedes.ts`: `listarSedes(q, signal)`, `crearSede`, `editarSede`,
  `marcarPrincipal`, `eliminarSede`, sobre `pedir<T>`.
- `SedesPage.tsx` usa `useConsulta` con `q` como dependencia, el mismo modal para crear y editar,
  y muestra los errores del API: el de campo bajo el input (`.hint.req`, `aria-invalid`) y el
  general en `.login-err` con `role="alert"`.

## Reutilización visual

`.det-back`, `.pagehd`, `.h1`, `.psub`, `.btn.btn-pri`, `.toolbar`, `.tb-search`, `.card.tblwrap`,
`.tbl`, `.prow`, `.cli-row`, `.cav.emp`, `.cli-nm`, `.tag-new` (PRINCIPAL), `.pz-count`,
`.rowact`, `.actbtn`, `.empty`, `components/ui/Modal`, `components/ui/Switch`, `.field`, `.lbl`,
`.req`, `.inp`, `.hint`, `.login-err`. Ninguna clase nueva.

`data-testid`: `sede-fila`, `sede-fila-nombre`, `sede-principal`, `sede-usuarios`, `sede-buscador`, `btn-crear-sede`,
`btn-guardar-sede`, `sede-editar`, `sede-eliminar`, `sede-error`, `sede-eliminar-error`, `btn-confirmar-eliminar-sede`, `sede-<campo>`,
`sede-<campo>-error`.

## Risks / Trade-offs

- **Conteo por texto** (D3): un usuario con la sede escrita distinta ("Duitama " vs "Duitama") no
  cuenta. Se mitiga con `iexact` y la semilla coherente; HU-019 lo resuelve con la llave foránea.
- **Renombrar propaga a `usuarios_usuario`** desde otra app: acoplamiento temporal y explícito,
  que desaparece con la llave foránea.
