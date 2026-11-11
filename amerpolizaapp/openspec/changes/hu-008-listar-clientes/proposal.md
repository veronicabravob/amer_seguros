# HU-008 — Listar y filtrar clientes

## Why

El listado de clientes es la puerta de entrada al trabajo diario del asesor y el prerrequisito de
la emisión de pólizas. `app/src/pages/clientes/ClientesListPage.tsx` ya tiene la tabla, los chips,
los filtros y la paginación, pero filtra en memoria sobre `mockData.ts`: los selectores de tipo y
ciudad no hacen nada, el conteo "358" está escrito a mano y nada se guarda. Este cambio crea la
entidad cliente en el backend y sirve el listado desde el API con filtrado y paginación del lado
del servidor.

## What Changes

- **App Django nueva `apps/clientes`** con el modelo `Cliente` (tipo, documento, nombres o razón
  social, contacto, ciudad y estado), heredando de `ModeloAuditable`, con columnas normalizadas
  para buscar sin mayúsculas ni acentos.
- **Endpoint** `GET /api/clientes?q=&estado=&tipo=&ciudad=&pagina=&tam=`: página de 25 por
  defecto, total filtrado, total de la agencia, contadores por estado para los chips, ciudades
  disponibles para el selector y, en cada fila, el conteo de pólizas.
- **Puntos de extensión para pólizas** en `apps/clientes/services.py` (`contar_polizas`,
  `anotar_conteo_polizas`): hoy devuelven 0 porque las pólizas llegan con E4/E5.
- **Permisos centralizados** en `apps/clientes/permisos.py` (tuplas de roles para consultar,
  editar y cambiar estado), aplicados con `apps.core.permisos.requiere_rol`.
- **Semilla** `apps/clientes/seed.py` con los 12 clientes anonimizados del prototipo.
- **Pantalla** `ClientesListPage.tsx` conectada al API (`app/src/api/clientes.ts`): buscador,
  chips con contador, selectores de tipo y ciudad, paginación real, filas atenuadas para los
  inactivos y estado vacío con "Limpiar filtros".

## Capabilities

### New Capabilities
- `clientes`: consulta del listado de clientes de la agencia con búsqueda, filtros combinables,
  contadores por estado y paginación del lado del servidor.

### Modified Capabilities
<!-- Ninguna. -->

## Impact

**Código nuevo**
- `api/apps/clientes/` (`models.py`, `schemas.py`, `services.py`, `permisos.py`, `api.py`,
  `seed.py`, `tests/`, migración inicial).
- `app/src/api/clientes.ts` y su prueba; `app/src/pages/clientes/ClientesListPage.test.tsx`.
- `e2e/specs/hu-008-listar-clientes.spec.ts`.

**Código modificado (cambios mínimos y aditivos en archivos compartidos)**
- `api/config/api.py`: monta el router en `/clientes`.
- `api/config/settings/base.py`: `apps.clientes` en `INSTALLED_APPS`.
- `app/src/components/ui/Chips.tsx`: `testId` opcional por chip.
- `app/src/styles/global.css`: una regla para atenuar la fila de un cliente inactivo.
- `app/src/pages/clientes/ClientesListPage.tsx`: datos del API en lugar del mock.

**No se toca**
- `apps/usuarios`, `apps/sedes`, `apps/core/permisos.py` (trabajo paralelo de E2).
