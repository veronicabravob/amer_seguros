## Context

- `PolizasListPage.tsx` y `ClientesListPage.tsx` ya tienen casillas `.ck` por fila y en el
  encabezado, la fila `.prow.sel` y la barra `.bulkbar`; la selección es un `Record<id, bool>`
  local sin reglas. Los listados se paginan en el servidor (25 por página, máximo 100).
- Los filtros de pólizas viven en la URL (`leerListado` / `escribirListado`); la búsqueda de
  pólizas es la global de la barra superior (HU-003). Los de clientes son estado local.
- La matriz de permisos (HU-020) vive en `apps/usuarios/permisos.py`; los endpoints se protegen con
  `requiere_permiso` y los servicios con `verificar_permiso` (que audita la denegación).
- La bitácora (`apps.core.models.Bitacora`) es el registro de auditoría común (HU-011).

## Goals / Non-Goals

**Goals**
- Reglas de selección claras y verificables en los dos listados.
- Un motor de lote reutilizable: HU-025 y HU-026 (y HU-016 cuando llegue) sólo registran acciones.
- Resultado por registro: un fallo no aborta el resto.

**Non-Goals**
- Seleccionar registros de varias páginas a la vez o "todo el universo filtrado".
- "Segmentar" clientes (sin criterios en la HU) y la renovación masiva real (HU-016, E6).
- Procesamiento en segundo plano de lotes.

## Decisions

### D1 — "Todo lo filtrado" es la página visible del filtro actual (CA-2, decisión abierta 2)

La casilla del encabezado marca todos los registros que el listado muestra en ese momento (la
página actual del filtro actual) y sólo esos, como pide CA-2 ("no los de todas las páginas"). La
barra dice "N seleccionadas · todas las de esta página". El backend recibe siempre la lista de
identificadores, nunca los filtros: el tamaño máximo de página (100) acota el lote.

### D2 — Pérdida de la selección (RN-1)

Con registros seleccionados, cambiar de chip, de filtro o de página abre un aviso
("Se perderá la selección de N …") con "Seguir sin la selección" y "Conservar la selección". Sólo
al confirmar se aplica el cambio y se vacía la selección. Cambiar la vista tabla/tarjetas no es un
cambio de filtro y conserva la selección.

Excepción: la búsqueda de pólizas se escribe en la barra superior, fuera del listado, y no puede
detenerse; si cambia con registros seleccionados la selección se vacía y la barra muestra
"Se limpió la selección porque cambió la búsqueda". En clientes el buscador es del listado y sí
pasa por el aviso.

### D3 — Contrato del lote

`POST /api/polizas/acciones-masivas` y `POST /api/clientes/acciones-masivas`:

```json
// entrada
{"accion": "enviar_aviso", "ids": [12, 15, 19]}
// salida 200
{"lote": "9f2c…", "accion": "enviar_aviso", "etiqueta": "Enviar aviso", "total": 3,
 "procesados": 2, "fallidos": 1,
 "resultados": [{"id": 12, "ok": true, "motivo": null},
                {"id": 15, "ok": false, "motivo": "El cliente no autorizó el tratamiento de datos"},
                {"id": 19, "ok": true, "motivo": null}]}
```

- `ids`: entre 1 y 100 (`LIMITE_LOTE`, decisión abierta 3), sin repetidos (se deduplican
  conservando el orden). Fuera de rango o acción desconocida → 422.
- El endpoint exige `<modulo>.ver`; la acción declara además su propio permiso de la matriz y, si
  el rol no lo tiene, el lote entero responde 403 `sin_permiso` (auditado, RN-2). Las reglas por
  registro (p. ej. `polizas.editar` con alcance "propias") se verifican dentro de la acción y
  fallan sólo ese registro.
- Un identificador que no existe o que el usuario no puede consultar (`polizas_visibles`, el
  queryset de clientes sin borradores) falla con "El registro no existe o no está disponible".

### D4 — Motor `apps/core/lotes.py`

`AccionMasiva(modulo, clave, etiqueta, permiso, consulta, ejecutar)` se registra con
`registrar(...)` desde el `AppConfig.ready()` de la app dueña. `ejecutar_lote(usuario, modulo,
clave, ids)`:

1. Valida la acción y los ids; verifica el permiso de la acción.
2. Carga los registros visibles con `consulta(usuario).in_bulk(ids)`.
3. Ejecuta cada registro dentro de su propio `transaction.atomic()`: lo hecho en un registro
   que falla se revierte y los demás siguen. `ReglaDeNegocio` (incluido `AccesoNegado`) y
   `ValidationError` dan el motivo; cualquier otra excepción se registra en el log y el motivo es
   genérico ("No se pudo procesar el registro").
4. Escribe un evento de bitácora del lote (D5) y devuelve el resultado (D3).

Punto de extensión HU-016: la renovación masiva se registrará como
`AccionMasiva("polizas", "renovar", permiso="polizas.editar", …)` cuando exista el servicio de
renovación de E6; hasta entonces no se registra y la interfaz no ofrece el botón.

### D5 — Auditoría por lote (RN-3)

Nueva acción de bitácora `accion_masiva` (migración `core.0003`). Un evento por lote con
`entidad = "lote"`, `entidad_id = <lote>`, el resumen ("Acción masiva «Enviar aviso» sobre 3
pólizas: 2 procesadas, 1 no") y en `datos` el módulo, la acción, los ids, los procesados y los
fallidos con su motivo. Los eventos que cada acción escriba sobre sus registros llevan
`datos.lote` para enlazarlos con el lote.

### D6 — Interfaz

- `app/src/data/seleccion.ts`: funciones puras (alternar, marcar todas, contar, ids, resumen del
  resultado). `useSeleccion(idsVisibles)` las envuelve.
- `components/seleccion/`: `BarraAcciones` (`.bulkbar`, `bulk-conteo`, `bulk-limpiar`,
  `bulk-accion-<clave>`), `ConfirmarLote` (`Modal`, "Se aplicará «X» a N pólizas"),
  `ResultadoLote` (`Modal`, procesados, no procesados y la lista de motivos) y
  `AvisoSeleccion` (D2). Reutilizan `.bulkbar`, `.bulkbtn`, `.btn`, `.btn-pri`, `.login-err`,
  `.hint` y `Modal`; no se crean clases nuevas.
- Casilla del encabezado `sel-todas`; casillas de fila `poliza-casilla` / `cliente-casilla`.
- Cada página declara sus acciones (`clave`, `etiqueta`, `permiso`) y sólo muestra las que el
  perfil puede ejecutar (`usePuede`). En esta versión ninguna acción con efectos está registrada:
  la exportación llega con HU-025 y el aviso al cliente con HU-026.

## Risks / Trade-offs

- Sin acciones registradas, CA-4 y CA-5 se verifican en esta HU con pruebas unitarias (una acción
  de prueba en pytest y el API simulado en Vitest); su prueba E2E llega con la primera acción real
  (HU-026, "Enviar aviso").
- Un lote de 100 registros se procesa en la misma petición; con acciones costosas habrá que
  moverlo a segundo plano (misma decisión pendiente que HU-025 RN-2).
