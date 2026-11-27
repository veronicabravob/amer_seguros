# HU-003 — Búsqueda global

## Why

La barra superior tiene el campo "Buscar póliza, cliente, documento…" conectado a
`SearchContext`, y desde HU-012 el listado de pólizas ya lo envía al API como `q`, pero sólo busca
por número y nombre del tomador, consulta en cada tecla y no distingue un resultado vacío por la
búsqueda de uno por los filtros. Este cambio completa la búsqueda global: número de póliza, nombre
del cliente, documento y aseguradora, sin distinguir mayúsculas ni acentos, con retardo y mínimo de
caracteres, combinada con los filtros por intersección y con su propio estado vacío. Se movió a E4
porque depende del listado de HU-012 (decisión abierta 1 del brief, opción a).

## What Changes

- **Backend** `services.buscar_texto`: número de póliza, nombre del tomador o del asegurado,
  documento (sin puntos ni guion) y aseguradora; normalización con `apps.core.busqueda` (columnas
  normalizadas, igual en SQLite y PostgreSQL).
- **Pantalla**: la búsqueda se aplica con 2 caracteres o más y 300 ms de retardo; estado vacío con
  el texto buscado y "Limpiar búsqueda"; Enter en la barra superior lleva al listado de pólizas
  desde cualquier otra pantalla.
- **Accesibilidad y pruebas**: el campo de la barra superior tiene etiqueta y `data-testid`.

## Capabilities

### New Capabilities
- `busqueda-global`: búsqueda de pólizas desde la barra superior.

### Modified Capabilities
<!-- Ninguna: el filtro del listado (polizas) ya declaraba que se combina con la búsqueda. -->

## Impact

**Código nuevo**
- `api/apps/polizas/tests/test_busqueda.py`, `app/src/context/useBusquedaAplicada.ts` y su
  prueba, `e2e/specs/hu-003-busqueda-global.spec.ts`.

**Código modificado**
- `api/apps/polizas/services.py`.
- `app/src/components/layout/Topbar.tsx`, `app/src/pages/polizas/PolizasListPage.tsx`.

**No se toca**
- Buscar clientes o configuración desde la barra superior, sugerencias, historial o resaltado
  (fuera de alcance del brief).
