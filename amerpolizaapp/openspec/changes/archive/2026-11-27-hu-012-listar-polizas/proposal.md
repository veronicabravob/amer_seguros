# HU-012 — Listar pólizas con filtros y vistas

## Why

El listado de pólizas es la pantalla más usada del producto: dice qué vence, qué está vencido y
qué hay que cobrar. Hoy `app/src/pages/polizas/PolizasListPage.tsx` filtra en memoria las 12
pólizas de `mockData.ts`, con un estado y unos días restantes escritos a mano, y los selectores de
aseguradora y ramo no hacen nada. Este cambio crea la entidad **póliza** en el backend, define con
precisión el estado de vigencia y los días (calculados contra la fecha del sistema) y sirve el
listado paginado desde el API. Además conecta los puntos de extensión que E1 y E3 dejaron en cero
a la espera de las pólizas.

## What Changes

- **App nueva `apps.polizas`** con el modelo `Poliza` (cliente tomador y asegurado, aseguradora,
  ramo, sede, asesor, riesgo, vigencia, liquidación guardada, marcas de renovación y beneficiario
  oneroso) y su semilla de 12 pólizas con fechas relativas a hoy.
- **Vigencia calculada** en `apps/polizas/vigencia.py`: estado (Vigente, Por vencer, Vencida),
  avance de 0 a 100 y etiqueta de días; nunca se almacena (RN-1..RN-3).
- **Endpoints** `GET /api/polizas` (paginado de 25, con conteos por chip y opciones de los
  selectores) y `GET /api/polizas/resumen` (conteos para los chips).
- **Alcance por sede**: el Administrador ve todas las sedes (decisión del producto); los demás
  perfiles ven las pólizas de su sede.
- **Puntos de extensión conectados**: conteo y lista de pólizas del cliente, pólizas emitidas y
  vigentes (HU-008..011), aseguradora con pólizas vigentes (HU-004 CA-6), ramo con pólizas
  (HU-005 RN-3) y sede con pólizas (HU-007).
- **Pantalla** `PolizasListPage.tsx` conectada al API, con los filtros en la URL, alternancia
  tabla/tarjetas, estado vacío con "Limpiar filtros" y paginación real.

## Capabilities

### New Capabilities
- `polizas`: consulta de pólizas con su estado de vigencia, filtros y vistas.

### Modified Capabilities
<!-- Ninguna: los puntos de extensión ya estaban especificados en clientes y catálogos. -->

## Impact

**Código nuevo**
- `api/apps/polizas/` (`models`, `vigencia`, `services`, `schemas`, `api`, `seed`, `tests/`).
- `app/src/api/polizas.ts`, `app/src/pages/polizas/PolizasListPage.test.tsx`.
- `e2e/specs/hu-012-listar-polizas.spec.ts`, `e2e/apoyo/polizas.ts`.

**Código modificado**
- `api/config/settings/base.py`, `api/config/api.py`.
- `api/apps/clientes/services.py`, `api/apps/catalogos/services.py`, `api/apps/sedes/services.py`.
- `app/src/pages/polizas/PolizasListPage.tsx`.
- e2e de HU-004 CA-6, HU-005 RN-3, HU-010 CA-2 y HU-011 CA-2/CA-4: los escenarios de pólizas
  usan pólizas reales en lugar de respuestas simuladas; HU-002 y HU-020 abren pólizas reales en
  lugar del identificador de ejemplo `PZ001`.
- `GET /api/clientes/{id}/polizas` devuelve sólo las pólizas que el usuario puede abrir (alcance
  por sede); el conteo de la ficha sigue siendo el del cliente.

**No se toca**
- El detalle de la póliza (HU-013), la búsqueda global (HU-003, aunque el API ya acepta `q`),
  crear, editar o renovar (HU-014, HU-016) y las acciones masivas (HU-024).
