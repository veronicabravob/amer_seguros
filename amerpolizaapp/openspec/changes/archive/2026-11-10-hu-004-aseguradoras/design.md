## Context

Ver `proposal.md` — *Why*. Lo que condiciona el diseño:

- **Base existente de E0/HU-001**: `ModeloAuditable`, `apps.core.services.guardar` (auditoría +
  `full_clean`), `registrar_evento` (bitácora), `requiere_rol`, el formato único de errores de
  `config/api.py` y, en el frontend, `pedir`, `ApiError` y `useConsulta`. Nada de eso se reinventa.
- **Todavía no existen las pólizas** (HU-014) ni los ramos (HU-005): dos reglas de esta HU (CA-6 y
  el conteo de ramos) dependen de ellos.
- **Todavía no existe el concepto de agencia** en el modelo: `Usuario` tiene `sede` como texto y el
  sistema atiende a una sola agencia.
- **Trabajo en paralelo**: HU-002 toca `App.tsx` y la navegación, HU-006/007 crean otras apps. Los
  archivos compartidos se tocan de forma mínima y aditiva.

## Goals / Non-Goals

**Goals**
- Modelo y API de aseguradoras con las reglas RN-1, RN-2 y RN-3 en el backend (`services.py`).
- Listado y formulario del prototipo conectados al API sin cambiar su aspecto.
- Dejar listo el punto de extensión de pólizas vigentes y el filtro `activa` que usará HU-014.

**Non-Goals**
- Comisión por ramo (HU-005), uso de los porcentajes en la liquidación (HU-015).
- Eliminación física, carga masiva, exportar (el botón "Exportar" sigue siendo decorativo, HU-025).
- Paginación en el servidor: el catálogo tiene decenas de filas, no miles.

## Decisions

### D1 — App `apps/catalogos` y modelo `Aseguradora`

`apps/catalogos/models.py`, heredando de `ModeloAuditable`:

| Campo | Tipo | Notas |
|---|---|---|
| `nombre` | `CharField(150)` | obligatorio |
| `nit` | `CharField(13, unique=True)` | canónico `NNN.NNN.NNN-D` (D2) |
| `email` | `EmailField`, en blanco | |
| `telefono`, `direccion`, `codigo_intermediario`, `cuenta_bancaria` | `CharField`, en blanco | |
| `link_pago` | `CharField(255)`, en blanco | texto libre: el prototipo muestra `www.linkdepago.com` sin esquema |
| `pct_iva`, `pct_retencion`, `pct_retencion_iva`, `pct_retencion_ica` | `DecimalField(5, 2)` | 0–100 (D3); `pct_iva` por defecto `19.00`, los demás `0.00` |
| `activa` | `BooleanField(default=True)` | |

Orden por `nombre`. La app `catalogos` ya figura en `ORDEN_APPS` del orquestador de semilla.

### D2 — NIT: formato, dígito de verificación y normalización (decisiones abiertas 1 y 2)

**Decisión.** Se **verifica el dígito de verificación** con el algoritmo de la DIAN (pesos
3, 7, 13, 17, 19, 23, 29, 37, 41 sobre los dígitos de derecha a izquierda; `r = suma mod 11`;
`dv = r` si `r < 2`, si no `11 − r`) y el NIT se **guarda siempre con puntos y guion**.

- `apps/catalogos/nit.py::normalizar_nit(texto)` quita espacios y puntos; acepta `NNNNNNNNN-D` o
  diez dígitos seguidos (el último es el DV) y devuelve `NNN.NNN.NNN-D`. Si no son 9 + 1 dígitos,
  lanza `ValidationError` "El NIT debe tener el formato NNN.NNN.NNN-D".
- Si el DV no corresponde: "El dígito de verificación del NIT no es válido".
- La unicidad se comprueba **después** de normalizar: `900.123.456-7` y `9001234567` no conviven.
- *Por qué:* los diez NIT del prototipo (aseguradoras reales, públicas) pasan el algoritmo, así que
  verificarlo no rompe la semilla y evita datos erróneos que después saldrían en la liquidación.
- *Búsqueda:* el buscador compara también contra el NIT sin puntos, para que `860026` encuentre
  `860.026.182-5`.

### D3 — Porcentajes

`DecimalField(max_digits=5, decimal_places=2)` con el validador `validar_porcentaje` (0 ≤ p ≤ 100,
mensaje "El porcentaje debe estar entre 0 y 100"). En el esquema de entrada son `Decimal`, nunca
`float`. El validador va en el modelo, así que lo aplica `guardar()` vía `full_clean()` y el API lo
devuelve como `422 entrada_invalida` con `campo` = nombre del porcentaje.

### D4 — Errores y su forma

| Situación | Estado | `codigo` | `campo` |
|---|---|---|---|
| Nombre o NIT vacíos, NIT mal formado o DV inválido, porcentaje fuera de rango | `422` | `entrada_invalida` | el campo |
| NIT ya registrado | `409` | `nit_duplicado` | `nit` |
| Inactivar con pólizas vigentes | `409` | `aseguradora_con_polizas_vigentes` | `activa` |
| Rol distinto de Administrador en escritura | `403` | `sin_permiso` | — |
| Id inexistente | `404` | `no_encontrado` | — |

El duplicado se detecta en el servicio antes de `guardar()` (así sale el mensaje de la HU y no el
genérico de Django); la restricción `unique` de la base queda como red de seguridad (`409
conflicto`).

### D5 — Endpoints (`apps/catalogos/api.py`, router `aseguradoras_router`)

| Método | Ruta | Rol | Entrada | Salida |
|---|---|---|---|---|
| GET | `/api/aseguradoras?q=&activa=` | sesión | — | `200 [AseguradoraOut]` |
| POST | `/api/aseguradoras` | Administrador | `AseguradoraIn` | `201 AseguradoraOut` |
| GET | `/api/aseguradoras/{id}` | sesión | — | `200 AseguradoraOut` |
| PUT | `/api/aseguradoras/{id}` | Administrador | `AseguradoraIn` | `200 AseguradoraOut` |
| PATCH | `/api/aseguradoras/{id}/estado` | Administrador | `{activa: bool}` | `200 AseguradoraOut` |

`AseguradoraIn` lleva los campos editables; `activa` no se cambia por PUT, sólo por el PATCH de
estado (así la regla de CA-6 tiene una sola puerta). `AseguradoraOut` añade `id`, `activa`,
`ramos` (conteo) y `creado_en`. Se monta en `config/api.py` con
`api.add_router("/aseguradoras", aseguradoras_router)`.

### D6 — Puntos de extensión hacia pólizas y ramos

`services.contar_polizas_vigentes(aseguradora) -> int` devuelve hoy `0` y está documentada como
el punto que HU-014 reemplazará por la consulta real. `cambiar_estado` la llama sólo al inactivar;
las pruebas la sustituyen con `monkeypatch` para cubrir CA-6. El conteo de ramos se resuelve en
`services.listar_aseguradoras` con una anotación; mientras HU-005 no exista vale `0`, y HU-005 lo
cambia por el conteo de sus comisiones.

### D7 — Agencia

No hay modelo de agencia: el sistema atiende a una agencia y el NIT es único en toda la base.
Todas las consultas pasan por `services._aseguradoras_de(usuario)`, que hoy devuelve todas; cuando
llegue la multi-agencia el filtro se añade ahí y la unicidad pasa a `(agencia, nit)`.

### D8 — Frontend

- `app/src/api/aseguradoras.ts`: tipos `Aseguradora` / `AseguradoraEntrada` y funciones
  `listarAseguradoras`, `obtenerAseguradora`, `crearAseguradora`, `actualizarAseguradora`,
  `cambiarEstadoAseguradora`, todas sobre `pedir`. Más `erroresPorCampo(error)`, que convierte un
  `ApiError` (409 con `campo` o 422 con `detalle`) en `{campo: mensaje}` para pintar el `.hint`.
- **Listado**: `useConsulta` con `q` (el servidor filtra) y sin `activa`; las pestañas separan en
  el cliente y muestran los dos conteos. Paginación local de 10 filas con `.pager`/`.pgb`. El botón
  de editar de cada fila lleva a `/configuracion/aseguradoras/nueva?id=<id>`.
- **Formulario**: el mismo componente sirve para alta y edición (`?id=`). Valida en el cliente sólo
  los obligatorios (CA-3, no se envía nada); el resto lo valida el API y el error se pinta en el
  `.hint` del campo. En edición aparece el botón "Inactivar"/"Activar". El botón decorativo
  "Guardar borrador" se retira: no tiene comportamiento en la HU.
- *Por qué `?id=` y no `/:id/editar`:* `App.tsx` lo modifica HU-002 en paralelo; reutilizar la ruta
  existente evita el conflicto. Cuando HU-002 se mezcle se puede abrir la ruta propia sin tocar
  la pantalla (sólo cambia de dónde sale el id).

### D9 — Reutilización visual

| Zona | Clases / componentes existentes |
|---|---|
| Listado | `.det-back`, `.pagehd`, `.tabs`/`.tab`/`.tab-ct`, `.toolbar`, `.tb-search`, `.card.tblwrap`, `.tbl`, `.prow`, `.cli-row`, `.cav.emp`, `.mono`, `.pz-count`, `.rowact`, `.actbtn`, `.pager`, `.pgb`, `.empty` |
| Formulario | `.cf-bar`, `.cf-grid`, `.card.fsec`, `.fsec-h`, `.fsec-b`, `.fgrid`, `.field`, `.lbl`, `.req`, `.inp`, `.hint`, `.btn`, `.btn-pri`, `.btn-gh` |
| Error general (403, 409 de CA-6) | `.login-err` (franja roja ya existente) |

Única adición a `global.css`: `.hint.err` y `.inp.err` (color y borde con `var(--red)`), el
"estado de error" de `.hint` que pide el brief. `data-testid`: `aseguradora-buscador`,
`aseguradora-fila`, `aseguradora-nombre`, `aseguradora-nit`, `aseguradora-telefono`,
`aseguradora-ramos`, `aseguradora-editar`, `tab-activas`, `tab-inactivas`,
`btn-crear-aseguradora`, `btn-guardar-aseguradora`, `btn-estado-aseguradora`,
`aseguradora-error`, `campo-<nombre>` en cada input y `error-<nombre>` en cada `.hint` de error.

### D10 — Semilla (decisión abierta 3)

`apps/catalogos/seed.py::sembrar` crea o actualiza por NIT las diez aseguradoras del prototipo con
sus datos de contacto, `pct_iva = 19.00` y el resto en `0.00`, activas. `limpiar` borra sólo esas
diez (por NIT). El conteo de ramos del mock no se siembra: sale de los ramos reales (HU-005).

## Risks / Trade-offs

- **DV obligatorio** → un NIT mal digitado se rechaza; es lo buscado, pero si apareciera una
  aseguradora extranjera sin NIT colombiano habría que abrir una excepción (HU nueva).
- **Sin paginación en el servidor** → aceptable para un catálogo; si crece, se añade `limit/offset`
  sin romper el contrato (la respuesta seguiría siendo una lista).
- **`?id=` en la ruta de alta** → deuda menor con salida clara (D8).
- **CA-6 sólo verificable con dobles** hasta HU-014 → la prueba unitaria sustituye el conteo y la
  E2E simula la respuesta `409` del API para verificar el mensaje en pantalla.

## Migration Plan

Migración inicial `catalogos/0001`. Sin datos previos. Vuelta atrás: revertir el frontend devuelve
las pantallas al mock; la tabla puede quedarse.

## Open Questions

- Si "Exportar" del listado debe funcionar ya (HU-025 lo cubre de forma transversal).
