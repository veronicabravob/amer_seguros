## 1. Backend `apps/parametros`

- [ ] 1.1 Crear la app con la base abstracta `CatalogoSimple` y los modelos `Cobertura`, `MotivoPoliza`, `EstadoSiniestro`, `TipoAfiliacion` (D1, D2) con su migración; verificar que `makemigrations --check` no reporta pendientes
- [ ] 1.2 Implementar el punto de extensión `usos.py` (`registrar_contador_de_uso`, `contar_usos`) (D4); verificar que hoy devuelve 0 y que suma los contadores registrados
- [ ] 1.3 Implementar el servicio común (listar, crear, editar, cambiar_estado, eliminar) (D5); verificar con pruebas **parametrizadas** sobre los cuatro catálogos: alta, nombre vacío, repetido con otras mayúsculas/acentos/espacios, mismo nombre en otro catálogo, búsqueda, edición, inactivación, borrado con y sin usos (monkeypatch)
- [ ] 1.4 Verificar las reglas propias: motivo con al menos una marca y filtro por acción (CA-4), color `#RRGGBB` (RN-2)
- [ ] 1.5 Exponer los cuatro sub-routers bajo `/api/parametros` con `requiere_rol(Administrador)` en las escrituras y montarlo en `config/api.py`; verificar con pruebas de contrato parametrizadas (200, 201, 204, 401, 403, 404, 409, 422)
- [ ] 1.6 Crear `apps/parametros/seed.py` (`sembrar`, `limpiar`) con los datos del prototipo y añadir `"parametros"` a `ORDEN_APPS`; verificar idempotencia

## 2. Frontend

- [ ] 2.1 Crear `app/src/api/parametros.ts` y `app/src/data/fechas.ts`; verificar `fechaCorta` con Vitest
- [ ] 2.2 Crear el componente común `pages/config/CatalogoSimple.tsx` y reescribir las cuatro pantallas sobre él; verificar con Vitest (listado, alta, error bajo el campo, cancelar, eliminar con error)

## 3. Cierre

- [ ] 3.1 Escribir `e2e/specs/hu-006-catalogos-simples.spec.ts` con un `test()` por Scenario (crear y buscar en cada catálogo)
- [ ] 3.2 Gate completo: ruff, makemigrations, pytest con cobertura, lint, tsc, Vitest, build y la suite E2E completa
- [ ] 3.3 Archivar el cambio y fusionar la spec en `openspec/specs/catalogos-simples/spec.md`
