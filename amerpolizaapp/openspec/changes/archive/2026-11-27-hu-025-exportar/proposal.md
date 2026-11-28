# HU-025 — Exportar listados

## Why

La agencia sigue trabajando con hojas de cálculo para informes y cruces, y hoy tiene que copiar a
mano lo que ve en pantalla. Este cambio permite bajar a Excel (o CSV) exactamente lo que está
filtrado o seleccionado en los listados de pólizas y de clientes, respetando los permisos: quien no
ve comisiones tampoco las recibe en el archivo.

## What Changes

- Nueva app `apps/exportaciones` (sin modelos): columnas por módulo construidas en el backend a
  partir de la matriz de HU-020, generación XLSX (openpyxl) y CSV UTF-8, nombre del archivo y
  auditoría de cada exportación.
- Endpoints `POST /api/exportar/polizas` y `POST /api/exportar/clientes`: `{formato, ids?, filtros?}`
  → archivo adjunto. Sin registros → 409 `exportacion_vacia`; más de 5 000 → 409
  `exportacion_grande` (sin segundo plano en esta versión, ver design D6).
- Dependencia nueva: `openpyxl` (`uv add openpyxl`).
- `services.polizas_filtradas` y `services.clientes_filtrados`: el mismo filtro y orden del listado.
- Interfaz: botón "Exportar" en la barra de herramientas de ambos listados (lo filtrado) y en la
  barra de acciones masivas (lo seleccionado), con un diálogo que indica cuántos registros se
  exportan y deja elegir XLSX o CSV; aviso cuando no hay nada que exportar.

## Capabilities

### New Capabilities
- `exportaciones`: exportación a XLSX y CSV de los listados de pólizas y clientes.

### Modified Capabilities
- `control-acceso`: las columnas de comisión tampoco salen en las exportaciones sin `comisiones.ver`.

## Impact

**Código nuevo / modificado**
- `api/apps/exportaciones/` (`columnas`, `archivos`, `services`, `api`, `tests/`), `api/config/api.py`,
  `api/config/settings/base.py`, `api/pyproject.toml`, `api/uv.lock`, `api/apps/core/models.py`
  (acción de bitácora `exportar` y su migración), `api/apps/polizas/services.py`,
  `api/apps/clientes/services.py`, `api/tests/test_permisos_endpoints.py`.
- `app/src/api/client.ts` (`descargar`), `app/src/api/exportar.ts`,
  `app/src/components/seleccion/Exportar.tsx`, `PolizasListPage.tsx`, `ClientesListPage.tsx` y sus
  pruebas.
- `e2e/specs/hu-025-exportar.spec.ts`.

**No se toca**
- Comisiones y liquidación de vendedores (HU-018, E6): su exportación queda fuera.
- Exportaciones en segundo plano, plantillas, selección de columnas y PDF.
