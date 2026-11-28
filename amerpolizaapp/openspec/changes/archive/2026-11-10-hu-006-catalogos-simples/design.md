## Context

- Cuatro catálogos con el mismo comportamiento y dos atributos propios (marcas en motivos, color
  en estados de siniestro). Los registros que los usarán (pólizas, anexos, siniestros,
  afiliaciones) todavía no existen.
- HU-007 dejó `apps/core/busqueda.py` (`normalizar`, `buscar`) para búsquedas sin mayúsculas ni
  acentos que funcionan igual en SQLite y PostgreSQL.
- Otro equipo crea `apps/catalogos` (aseguradoras, ramos) en paralelo; para no pisarse, estos
  catálogos viven en una app propia, `apps/parametros`.

## Goals / Non-Goals

**Goals**
- Un solo servicio y un solo juego de validaciones para los cuatro catálogos.
- Pruebas parametrizadas: la misma batería corre contra los cuatro.
- Dejar listo el punto en el que pólizas y siniestros dirán "este elemento está en uso".

**Non-Goals**
- Consumir los catálogos en los formularios de póliza, anexo y siniestro (HU-014, HU-027, HU-030).
- Edición masiva, reordenamiento manual o jerarquías.

## Decisions

### D1 — Cuatro modelos sobre una base abstracta (decisión abierta 1)

```python
class CatalogoSimple(ModeloAuditable):          # abstract
    nombre             = CharField(120)          # obligatorio, espacios colapsados
    nombre_normalizado = CharField(120, unique=True, editable=False)   # RN-1
    activo             = BooleanField(default=True)                     # RN-3

class Cobertura(CatalogoSimple): ...
class MotivoPoliza(CatalogoSimple):
    cancelacion = BooleanField(default=False)
    no_renovacion = BooleanField(default=False)
    anexo = BooleanField(default=False)
class EstadoSiniestro(CatalogoSimple):
    color = CharField(7, validators=[RegexValidator(r"^#[0-9A-Fa-f]{6}$")])  # RN-2, en mayúsculas
class TipoAfiliacion(CatalogoSimple): ...
```

*Por qué no una tabla genérica con discriminador:* los atributos propios y las futuras llaves
foráneas (`Poliza.motivo_cancelacion → MotivoPoliza`, `Siniestro.estado → EstadoSiniestro`) son
más claras e íntegras con tablas separadas. La unicidad "dentro de cada catálogo" sale gratis: cada
tabla tiene su propio `unique` sobre `nombre_normalizado`.

*Normalización:* `nombre_normalizado = apps.core.busqueda.normalizar(nombre)` (minúsculas, sin
acentos, espacios colapsados). RN-1 pide ignorar mayúsculas y espacios; ignorar también acentos es
más estricto ("Conyuge" choca con "Cónyuge") y evita duplicados que sólo difieren en una tilde.

### D2 — Motivos: varias marcas, al menos una (decisión abierta 2)

Un motivo PUEDE tener varias marcas a la vez: el prototipo ya trae "Cambio de asesor" con
Cancelación y No renovación. Lo que CA-4 pide es que **cada acción ofrezca sólo los motivos con su
marca**: `GET /api/parametros/motivos?accion=cancelacion|no_renovacion|anexo`. Un motivo sin
ninguna marca no aparecería en ninguna acción, así que se rechaza (`422`, campo `cancelacion`).

### D3 — Edición permitida, el nombre se puede corregir (decisión abierta 3)

`PUT /{id}` permite renombrar y cambiar los atributos propios, con la misma regla de unicidad. Los
registros futuros guardarán la llave del elemento, no su texto, así que corregir una errata se
refleja en todos; la bitácora conserva el nombre anterior (`datos.antes`).

### D4 — Punto de extensión de usos (RN-3)

`apps/parametros/usos.py`:

```python
def registrar_contador_de_uso(modelo: type[CatalogoSimple], contador: Callable[[CatalogoSimple], int]) -> None
def contar_usos(elemento: CatalogoSimple) -> int   # suma de los contadores del modelo; hoy 0
```

Cuando HU-014 cree `Poliza`, registrará en su `AppConfig.ready()` algo como
`registrar_contador_de_uso(Cobertura, lambda c: c.polizas.count())`. `services.eliminar` consulta
`contar_usos`: con usos responde `409 en_uso` ("… está en uso en N registro(s): inactívalo en lugar
de eliminarlo"); sin usos borra (`204`). `PATCH /{id}/estado` activa o inactiva siempre. Las
pruebas simulan usos con `monkeypatch`.

### D5 — Servicio común y router generado

`services.py` recibe la clase del modelo: `listar(modelo, q, activo, accion)`,
`crear(modelo, usuario, datos)`, `editar(modelo, usuario, id, datos)`,
`cambiar_estado(modelo, usuario, id, activo)`, `eliminar(modelo, usuario, id)`. Nombre repetido →
`409 nombre_duplicado` con `campo="nombre"`; formato (nombre vacío, color inválido, motivo sin
marcas) → `422 entrada_invalida` con su campo, vía `full_clean()` en `guardar`. Cada escritura
deja un evento en la bitácora.

`api.py` arma un sub-router por catálogo con una fábrica (`_router_de(definicion)`) y los monta en
un router `parametros`:

| Método | Ruta (bajo `/api/parametros/<catalogo>`) | Rol | Respuesta |
|---|---|---|---|
| GET | `?q=&activo=` (+ `accion=` en motivos) | cualquiera con sesión | `200 [Out]` por nombre |
| POST | `` | Administrador | `201 Out` · `409` · `422` |
| PUT | `/{id}` | Administrador | `200 Out` · `404` · `409` · `422` |
| PATCH | `/{id}/estado` `{activo}` | Administrador | `200 Out` |
| DELETE | `/{id}` | Administrador | `204` · `409 en_uso` |

`Out = {id, nombre, activo, creado_en}` + `{cancelacion, no_renovacion, anexo}` en motivos +
`{color}` en estados de siniestro.

*Rutas:* el brief proponía `/api/coberturas`, `/api/motivos-poliza`, etc. Se agrupan bajo
`/api/parametros/…` porque viven en una sola app y un solo router, y para no ocupar prefijos de
primer nivel que otras épicas podrían necesitar (`/api/siniestros`).

### D6 — Frontend: un componente común

`pages/config/CatalogoSimple.tsx` recibe la configuración de cada catálogo (títulos, textos,
prefijo de `data-testid`, columnas extra, campos extra del modal y conversión a la entrada del
API). Las cuatro pantallas quedan en ~30–60 líneas cada una. Fecha de creación con
`data/fechas.ts → fechaCorta(iso)` ("10 Nov 2026"), el formato que ya mostraba el prototipo.

## Reutilización visual

`.det-back`, `.pagehd`, `.h1`, `.psub`, `.btn.btn-pri`, `.btn`, `.toolbar`, `.tb-search`,
`.card.tblwrap`, `.tbl`, `.prow`, `.cli-nm`, `.tc`, `.rowact`, `.actbtn`, `.pager`, `.empty`,
`.badge` + `.b-dot` + `.st-off` (inactivo), `.badge` con el color del estado, `.sini-sw`,
`.sini-pick`, `agFlag()` (marcas de motivos), `.trow`/`.trow-l`, `.hint`, `.field`, `.lbl`,
`.req`, `.inp`, `.login-err`, `components/ui/Modal`, `components/ui/Switch`. Ninguna clase nueva.

`data-testid` con prefijo por catálogo (`cobertura`, `motivo`, `estado-siniestro`,
`tipo-afiliacion`): `<p>-fila`, `<p>-fila-nombre`, `<p>-fecha`, `<p>-inactivo`, `<p>-buscador`,
`btn-crear-<p>`, `btn-guardar-<p>`, `<p>-nombre`, `<p>-nombre-error`, `<p>-error`, `<p>-editar`,
`<p>-eliminar`, `btn-confirmar-eliminar-<p>`, `<p>-eliminar-error`, más `motivo-marca-*`,
`estado-siniestro-color`.

## Risks / Trade-offs

- **Unicidad con acentos** (D1): más estricta que la HU; anotada para revisión.
- **El punto de extensión depende de que cada HU futura registre su contador.** Si una lo olvida,
  el borrado de un elemento usado fallará igual por la llave foránea (`PROTECT` → `409
  conflicto`), así que el riesgo es un mensaje menos claro, no pérdida de datos.
