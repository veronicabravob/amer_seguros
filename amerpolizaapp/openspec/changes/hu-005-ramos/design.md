## Context

Ver `proposal.md`. Se construye sobre `apps/catalogos` de HU-004 (`Aseguradora`,
`validar_porcentaje`, el patrón `services` / `schemas` / `api`, el módulo `app/src/api/` y la
edición por `?id=`). Las pólizas aún no existen (HU-014) y el cálculo de prima y comisión es de
HU-015: aquí sólo se **configura**.

## Goals / Non-Goals

**Goals**
- Ramo + subramo únicos, comisión por aseguradora en `Decimal`, marcas de IVA y mapa de oportunidad.
- Una función de resolución de la comisión aplicable lista para HU-015.
- Listado y formulario del prototipo conectados al API sin cambiar su aspecto.

**Non-Goals**
- Cálculo de prima, IVA y comisión (HU-015); pantalla del mapa de oportunidad; comisiones por año
  del vendedor (HU-017); base de la comisión (ver D6).

## Decisions

### D1 — Ramo principal: lista fija en código (decisión abierta 1)

`Ramo.Principal` es un `TextChoices` con las ocho líneas del prototipo (Autos/Vehículos,
Cumplimiento, Responsabilidad Civil, Vida, Salud, Transporte, Todo Riesgo, Manejo); el valor es la
propia etiqueta. *Por qué:* las líneas de negocio cambian con una decisión comercial, no a diario,
y HU-006 (catálogos simples) no las incluye. Si hiciera falta administrarlas, se migra a tabla con
una migración de datos sin tocar el contrato del API (el valor sigue siendo texto).

### D2 — Modelos

`Ramo(ModeloAuditable)`: `ramo_principal` (choices D1), `subramo` (`CharField(120)`),
`calcular_iva_gastos` (`False`), `mostrar_mapa_oportunidad` (`True`, como el prototipo), `activo`
(`True`). Restricción `UniqueConstraint(ramo_principal, Lower(subramo))` como red de seguridad; el
servicio comprueba antes con `subramo__iexact` (tras quitar espacios) y lanza
`ReglaDeNegocio("ramo_duplicado", "Ya existe un ramo con este ramo principal y subramo",
campo="subramo")` → `409`.

`ComisionRamo`: `ramo` (FK, `CASCADE`), `aseguradora` (FK, `PROTECT`: una aseguradora con ramos no
se borra), `pct` (`DecimalField(5,2)`, `validar_porcentaje`), `gastos_defecto`
(`DecimalField(14,2)`, ≥ 0, dinero en pesos), `orden`. Única por `(ramo, aseguradora)`. La de menor
`orden` es la **aseguradora principal** del listado; el "+N" es `len(comisiones) − 1`.

### D3 — Comisiones en el alta y la edición

`RamoIn.comisiones: list[{aseguradora_id, pct, gastos_defecto=0}]`. El servicio, dentro de una
transacción: valida que no se repita ninguna aseguradora (`409 aseguradora_repetida`, campo
`comisiones`), que existan (`422`, campo `comisiones`) y que estén activas, salvo las que el ramo ya
tenía asociadas (una aseguradora inactivada después no obliga a reescribir el ramo); luego
**reemplaza** el conjunto completo y valida cada fila con `full_clean` (rango del porcentaje →
`422` con `campo = "comisiones"` y el mensaje "El porcentaje debe estar entre 0 y 100").

### D4 — Ramo sin aseguradoras (decisión abierta 2)

Se **permite**: CA-1 sólo exige ramo principal y subramo, y la HU-014 ofrecerá en el asistente
sólo los ramos que tengan comisión para la aseguradora elegida. El listado muestra "Sin
aseguradoras".

### D5 — Resolución de la comisión aplicable (para HU-015)

`services.comision_aplicable(ramo, aseguradora) -> Decimal | None`: el porcentaje configurado para
esa pareja, o `None` si la aseguradora no está asociada al ramo. No hay valores por defecto
implícitos: un `None` lo tiene que tratar quien liquida.

### D6 — Base de la comisión (decisión abierta 3)

No se configura aquí. El porcentaje del ramo es "qué paga la aseguradora"; si se aplica sobre prima
neta o sobre el valor de agencia es una regla de la liquidación (HU-015) y de la comisión del
vendedor (HU-017). Queda anotada como pregunta abierta para HU-015.

### D7 — Inactivación y eliminación (RN-3)

- `PATCH /api/ramos/{id}/estado {activo}`: siempre permitido; bitácora `cambiar_estado`.
- `DELETE /api/ramos/{id}`: si `contar_polizas_del_ramo(ramo) > 0` →
  `409 ramo_con_polizas` "No se puede eliminar el ramo: tiene N pólizas asociadas. Inactívalo en su
  lugar."; si no, borra (con sus comisiones) y deja evento `eliminar` en la bitácora → `204`.
- `contar_polizas_del_ramo` es el punto de extensión (como `contar_polizas_vigentes` en HU-004):
  devuelve 0 hasta HU-014; las pruebas lo sustituyen con `monkeypatch`, y la E2E simula el `409`.

### D8 — Endpoints (`ramos_router` en `apps/catalogos/api.py`, montado en `/api/ramos`)

| Método | Ruta | Rol | Entrada | Salida |
|---|---|---|---|---|
| GET | `/api/ramos?q=&activo=` | sesión | — | `200 [RamoOut]` |
| POST | `/api/ramos` | Administrador | `RamoIn` | `201 RamoOut` |
| GET | `/api/ramos/{id}` | sesión | — | `200 RamoOut` |
| PUT | `/api/ramos/{id}` | Administrador | `RamoIn` | `200 RamoOut` |
| PATCH | `/api/ramos/{id}/estado` | Administrador | `{activo}` | `200 RamoOut` |
| DELETE | `/api/ramos/{id}` | Administrador | — | `204` |

`RamoOut`: `id, ramo_principal, subramo, calcular_iva_gastos, mostrar_mapa_oportunidad, activo,
creado_en, comisiones: [{aseguradora_id, aseguradora_nombre, aseguradora_pct_iva, pct,
gastos_defecto}], aseguradora_principal (nombre o null), adicionales (int)`.

Búsqueda: `q` contra `subramo`, `ramo_principal` y `comisiones__aseguradora__nombre`
(`icontains`, `distinct`). Las consultas usan `prefetch_related` de comisiones y aseguradoras para
no hacer una consulta por fila.

### D9 — Conteo de ramos en aseguradoras

`services._anotar_ramos` (HU-004 D6) pasa a `Count("comisiones_ramo__ramo", distinct=True)`.

### D10 — Frontend

- `app/src/api/ramos.ts`: tipos, `RAMOS_PRINCIPALES`, funciones sobre `pedir` y `fechaCorta(iso)`
  ("10 Nov 2026", el formato que ya mostraba el prototipo). Reutiliza `erroresPorCampo` de
  `aseguradoras.ts`.
- **Listado**: igual que el de aseguradoras (búsqueda al API, pestañas con conteo, paginación local
  de 10). Columna "Nombre" = subramo, con el ramo principal debajo; "+N" en `.pz-count` (como el
  prototipo); IVA en gastos con `agFlag()` de `helpers.ts`.
- **Formulario**: el `select.inp` de ramo principal, el subramo, los dos `Switch` existentes y la
  tabla de comisiones del prototipo, ahora editable: por fila un `select.sel` de aseguradoras
  activas, `% Comisión` y `Gastos por defecto` en `.inp`, `% IVA` de la aseguradora (sólo lectura)
  y un `.actbtn` para quitar la fila; "Agregar" añade una fila. En edición: "Inactivar"/"Activar" y
  "Eliminar". Errores: obligatorios en el cliente (ramo principal y subramo, sin petición) y los del
  API en el `.hint.err` del campo o en la franja `.login-err` (comisiones, 403, 409 de RN-3).

### D11 — Reutilización visual

| Zona | Clases / componentes existentes |
|---|---|
| Listado | `.det-back`, `.pagehd`, `.tabs`, `.toolbar`, `.tb-search`, `.card.tblwrap`, `.tbl`, `.prow`, `.cli-nm`, `.pz-count`, `.ag-yes`/`.ag-no` (`agFlag`), `.rowact`, `.actbtn`, `.pager`, `.pgb`, `.empty` |
| Formulario | `.cf-bar`, `.cf-grid`, `.card.fsec`, `.fsec-*`, `.fgrid`, `.field`, `.lbl`, `.req`, `.inp`, `.sel`, `.hint.err`, `.trow`, `Switch`, `.tbl`, `.money`, `.btn`, `.btn-sm`, `.btn-pri`, `.btn-gh`, `.actbtn`, `.login-err` |

Sin CSS nuevo. `data-testid`: `ramo-buscador`, `ramo-fila`, `ramo-nombre`, `ramo-principal`,
`ramo-aseguradora`, `ramo-mas`, `ramo-iva`, `ramo-fecha`, `ramo-editar`, `tab-activos`,
`tab-inactivos`, `btn-crear-ramo`, `campo-ramo_principal`, `campo-subramo`, `switch-iva-gastos`,
`switch-mapa`, `btn-agregar-comision`, `comision-fila`, `comision-aseguradora`, `comision-pct`,
`comision-gastos`, `comision-quitar`, `btn-guardar-ramo`, `btn-estado-ramo`, `btn-eliminar-ramo`,
`ramo-error`, `error-<campo>`.

### D12 — Semilla

Los diez ramos del prototipo, con su ramo principal deducido (p. ej. "Autos / Vehículos livianos" →
Autos/Vehículos + "Vehículos livianos"; "Seriedad" → Cumplimiento + "Seriedad") y, para cada uno,
la aseguradora principal del prototipo más las adicionales tomadas en orden de la semilla de
HU-004 hasta completar el "+N" (máximo nueve). Porcentajes y gastos de ejemplo fijos. Idempotente
por `(ramo_principal, subramo)`; `limpiar` borra sólo esos ramos.

## Risks / Trade-offs

- **Lista fija de ramos principales** → agregar uno exige desplegar; aceptable (D1).
- **Reemplazo completo de comisiones en PUT** → simple y predecible; si dos administradores editan a
  la vez gana el último (igual que el resto de catálogos).
- **RN-3 sólo verificable con dobles hasta HU-014** → misma estrategia que CA-6 de HU-004.

## Migration Plan

Migración `catalogos/0002` (Ramo, ComisionRamo). Sin datos previos.

## Open Questions

- Base de la comisión (prima neta o agencia): para HU-015/HU-017 (D6).
