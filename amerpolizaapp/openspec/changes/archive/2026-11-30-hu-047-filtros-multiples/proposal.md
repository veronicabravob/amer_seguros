# HU-047 — Filtros múltiples, con búsqueda y exclusión, iguales en toda la aplicación

## Why

La clienta pidió (30-nov) que en los tableros y «en toda parte» los filtros permitan elegir uno o
varios valores, buscar dentro de ellos, combinarlos o excluir («Todos menos…», «Seleccionar
todo»), con buen rendimiento y funcionando igual en todas las pantallas. Hoy cada listado tiene
`<select>` de un solo valor, chips de un solo estado, el tablero no se puede filtrar, unas
pantallas guardan los filtros en la URL y otras no, y no hay un «Limpiar filtros» uniforme.

## What Changes

- **Componente único** `app/src/components/filtros/FiltroMultiple.tsx`: botón con resumen
  («Todos los ramos», «Autos», «3 ramos», «Todos menos 2»), panel con búsqueda sin tildes ni
  mayúsculas, casillas, «Seleccionar todo» / «Ninguno» sobre lo buscado, modo Incluir / Excluir,
  conteo opcional por opción, «Limpiar», teclado y ARIA (listbox multiselección, foco atrapado),
  hoja inferior en móvil. Lo marcado se aplica al cerrar el panel (una consulta, no una por clic).
- **Chips de estado de varios a la vez** (`Chips` con `active` como lista): «Todos» limpia; cada
  chip se suma o se quita. Mismo patrón en pólizas, clientes, Por cobrar y recibos.
- **«Limpiar filtros» y filtros activos visibles** (`LimpiarFiltros`) en cada pantalla con filtros.
- **Estado en la URL** con el mismo formato en todas las pantallas: `?ramo=1&ramo=2`,
  `?ramo_excluir=3`, `?estado=vigente&estado=vencida`.
- **Backend**: helper común `apps/core/filtros.py` (`Ids`, `Valores`, `Textos`, `aplicar`,
  `filtrar_por_condiciones`, `total_de`): listas por clave repetida o con comas, `_excluir`,
  validación (ids positivos, valores conocidos, máximo 100) y `__in` / `exclude` en el queryset.
  Un único valor (`?ramo=5`) sigue funcionando.
- **Pantallas**: tablero (nuevos filtros por aseguradora, ramo y vendedor, con
  `GET /api/dashboard/opciones` cacheado en el frontend), Por cobrar, recibos, giros, pagos de
  comisiones, clientes, usuarios (perfil), pólizas y exportaciones (HU-025) con los mismos filtros.

## Capabilities

### New Capabilities

- `filtros-multiples`: filtros de selección múltiple con búsqueda y exclusión, chips de varios a
  la vez, «Limpiar filtros», estado en la URL y convención común de parámetros del API.

### Modified Capabilities

_(ninguna en su texto: los requisitos existentes de cada listado siguen valiendo con un valor; la
nueva capacidad los amplía a varios)_

## Impact

- `api/apps/core/filtros.py` (nuevo) y los esquemas/servicios de `polizas`, `clientes`, `cobros`
  (por cobrar, recibos, giros, pagos de comisión), `usuarios`, `tablero` y `exportaciones`.
- `app/src/components/filtros/` (nuevo), `components/ui/Chips.tsx`, `api/cache.ts` (nuevo),
  `styles/global.css` y las páginas con filtros.
- Sin migraciones: los filtros usan llaves foráneas (indexadas) y columnas ya indexadas.
- Fuera de alcance: selectores que eligen el sujeto de una vista y no filtran un listado (la sede
  de la caja que se cuadra, el vendedor del informe de comisiones HU-018) y las pestañas
  Activos / Inactivos de los catálogos.
