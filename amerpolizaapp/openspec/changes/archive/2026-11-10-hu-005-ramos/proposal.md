# HU-005 — Gestionar ramos y subramos

## Why

El ramo es lo que le dice al sistema qué comisión y qué impuestos aplican a una póliza. Hoy
`config/RamosListPage.tsx` y `config/RamoFormPage.tsx` pintan datos simulados: el formulario no
guarda, la tabla de comisiones es fija y el "+N" del listado es un texto escrito a mano. Sin ramos
reales no hay asistente de póliza (HU-014) ni cálculo de prima y comisión (HU-015). Este cambio
vuelve real la estructura ramo principal → subramo → comisión por aseguradora, sobre las
aseguradoras de HU-004.

## What Changes

- **Modelos** en `apps/catalogos`: `Ramo` (ramo principal de una lista fija, subramo, marcas
  "Calcular IVA a gastos de expedición" y "Mostrar en mapa de oportunidad", `activo`) y
  `ComisionRamo` (ramo + aseguradora + porcentaje de comisión + gastos por defecto, con orden: la
  primera es la aseguradora principal del listado).
- **Unicidad** de la combinación ramo principal + subramo, sin distinguir mayúsculas.
- **Endpoints** `GET/POST /api/ramos`, `GET/PUT/DELETE /api/ramos/{id}` y
  `PATCH /api/ramos/{id}/estado`. El alta y la edición reciben
  `comisiones: [{aseguradora_id, pct, gastos_defecto}]`. Escritura sólo para Administrador.
- **RN-3**: un ramo con pólizas asociadas no se elimina, sólo se inactiva. El conteo de pólizas es
  un punto de extensión (`contar_polizas_del_ramo`) que hoy devuelve 0.
- **`comision_aplicable(ramo, aseguradora)`**: la función que consumirá el cálculo de HU-015.
- **Conteo de ramos** en el listado de aseguradoras (HU-004): deja de ser 0 fijo y cuenta los ramos
  asociados.
- **Frontend**: módulo `app/src/api/ramos.ts`; listado con búsqueda por ramo o aseguradora,
  pestañas Activos/Inactivos, aseguradora principal con "+N", marca de IVA y fecha de creación;
  formulario de alta y edición (`/configuracion/ramos/nuevo?id=<id>`) con filas de comisión
  editables, activar/inactivar y eliminar.
- **Semilla**: los ramos del prototipo con sus aseguradoras.

## Capabilities

### New Capabilities
- `ramos`: registro, edición, búsqueda, inactivación y eliminación protegida de ramos y subramos
  con su comisión por aseguradora y sus marcas de cálculo.

### Modified Capabilities
<!-- Ninguna: el conteo de ramos de HU-004 ya estaba especificado; sólo se alimenta con datos reales. -->

## Impact

**Código nuevo**: `Ramo` y `ComisionRamo` (+ migración `catalogos/0002`), servicios, esquemas y
router de ramos; `app/src/api/ramos.ts`; `e2e/specs/hu-005-ramos.spec.ts`.

**Código modificado**: `apps/catalogos/{models,services,schemas,api,seed}.py`; `config/api.py`
(monta `/api/ramos`, una línea); `RamosListPage.tsx` y `RamoFormPage.tsx` (del mock al API).

**No se toca**: `App.tsx` (HU-002 en paralelo; la edición usa `?id=` como en HU-004),
`PolizaCreatePage.tsx` (su selector de ramos sigue simulado hasta HU-014).

**Dependencias nuevas**: ninguna.
