# HU-006 — Catálogos simples de configuración

## Why

Coberturas, motivos de estado de póliza, estados de siniestro y tipos de afiliación comparten el
mismo comportamiento —listado con buscador, alta en un modal, nombre único— y hoy son cuatro
pantallas casi idénticas (`config/CoberturasPage.tsx`, `MotivosPage.tsx`, `SiniestrosPage.tsx`,
`AfiliacionPage.tsx`) sobre `mockData.ts`: nada se guarda y el botón "Crear" de tres de ellas ni
siquiera agrega la fila. Especificarlos como una sola capacidad evita cuatro implementaciones
distintas y deja listas las opciones que después consumirán los formularios de póliza, anexo,
siniestro y afiliación (HU-014, HU-027, HU-030).

## What Changes

- **App Django nueva `apps/parametros`** con una base abstracta `CatalogoSimple` (nombre único por
  catálogo, marca `activo`, auditoría) y cuatro modelos: `Cobertura`, `MotivoPoliza` (marcas
  `cancelacion`, `no_renovacion`, `anexo`), `EstadoSiniestro` (`color` `#RRGGBB`) y
  `TipoAfiliacion`.
- **Un servicio común** para los cuatro (listar, crear, editar, activar/inactivar, eliminar) y un
  **punto de extensión de usos** que decide si un elemento se elimina o sólo se inactiva (RN-3);
  hoy no hay pólizas ni siniestros, así que devuelve 0.
- **Endpoints** bajo `/api/parametros/{coberturas|motivos|estados-siniestro|tipos-afiliacion}`:
  `GET`, `POST`, `PUT /{id}`, `PATCH /{id}/estado`, `DELETE /{id}`. Escriben sólo los
  Administradores.
- **Un componente común de pantalla** (`pages/config/CatalogoSimple.tsx`) que reutiliza las clases
  existentes; las cuatro pantallas pasan a ser configuraciones de ese componente conectadas al API
  (`app/src/api/parametros.ts`).
- **Semilla** `apps/parametros/seed.py` con los elementos del prototipo.

## Capabilities

### New Capabilities
- `catalogos-simples`: mantenimiento de los cuatro catálogos simples (alta, edición, búsqueda,
  inactivación y borrado protegido), con las marcas de los motivos y el color de los estados de
  siniestro.

### Modified Capabilities
<!-- Ninguna. -->

## Impact

**Código nuevo**
- `api/apps/parametros/` (`models.py`, `schemas.py`, `services.py`, `usos.py`, `api.py`,
  `seed.py`, `tests/`, migración inicial).
- `app/src/api/parametros.ts`, `app/src/data/fechas.ts`, `app/src/pages/config/CatalogoSimple.tsx`
  y sus pruebas.
- `e2e/specs/hu-006-catalogos-simples.spec.ts`.

**Código modificado (cambios mínimos y aditivos en archivos compartidos)**
- `api/config/api.py`: monta el router en `/parametros`.
- `api/config/settings/base.py`: `apps.parametros` en `INSTALLED_APPS`.
- `api/apps/core/management/commands/seed.py`: `"parametros"` en `ORDEN_APPS`.
- Las cuatro pantallas de `app/src/pages/config/`.

**Reutiliza** el helper `apps/core/busqueda.py` creado en HU-007.
