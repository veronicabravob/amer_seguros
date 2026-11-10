## 1. Base compartida

- [x] 1.1 Crear `apps/core/busqueda.py` con `normalizar(texto)` y `buscar(queryset, texto, *campos)`; verificar con pruebas de mayúsculas, acentos, espacios sobrantes y texto vacío

## 2. Backend `apps/sedes`

- [x] 2.1 Crear la app y el modelo `Sede` (D1) con su migración, la restricción de principal única y el registro en `INSTALLED_APPS`; verificar que `makemigrations --check` no reporta pendientes
- [x] 2.2 Implementar `services.crear_sede`, `editar_sede`, `marcar_principal` con la invariante RN-1 (D2); verificar con pruebas de primera sede, traslado y desmarcado de la única principal
- [x] 2.3 Implementar la unicidad del nombre (RN-2) y la validación del correo (CA-3); verificar con pruebas de nombre repetido con otras mayúsculas/acentos y correo inválido
- [x] 2.4 Implementar `contar_usuarios`, el listado anotado y la búsqueda (D3, D4); verificar con pruebas del conteo y de la búsqueda por nombre y ciudad
- [x] 2.5 Implementar `eliminar_sede` con borrado protegido y la propagación del nombre al renombrar; verificar con pruebas de sede con usuarios, sede principal con otras sedes y renombre
- [x] 2.6 Exponer el router (`GET/POST /api/sedes`, `PUT/DELETE /api/sedes/{id}`, `PATCH /api/sedes/{id}/principal`) con `requiere_rol(Administrador)` en las escrituras y montarlo en `config/api.py`; verificar con pruebas de contrato (201, 200, 204, 403, 404, 409, 422)
- [x] 2.7 Crear `apps/sedes/seed.py` (`sembrar`, `limpiar`) y poner `"sedes"` antes de `"usuarios"` en `ORDEN_APPS`; verificar idempotencia y que Duitama queda principal con sus usuarios contados

## 3. Frontend

- [x] 3.1 Crear `app/src/api/sedes.ts` con las cinco llamadas; verificar con `tsc -b`
- [x] 3.2 Conectar `SedesPage.tsx` al API: listado con buscador, crear/editar en el modal, eliminar y errores por campo; verificar con pruebas de Vitest (listado, error de correo, error de borrado)

## 4. Cierre

- [x] 4.1 Escribir `e2e/specs/hu-007-sedes.spec.ts` con un `test()` por Scenario de la spec
- [x] 4.2 Gate completo: ruff, makemigrations, pytest con cobertura, lint, tsc, Vitest, build y la suite E2E completa
- [x] 4.3 Archivar el cambio y fusionar la spec en `openspec/specs/sedes/spec.md`
