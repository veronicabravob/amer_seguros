# HU-004 — Gestionar aseguradoras

## Why

Las aseguradoras son la raíz del dominio: sin ellas no hay ramos (HU-005), ni pólizas (HU-014), ni
liquidación de comisiones y retenciones (HU-015, HU-018). Hoy `config/AseguradorasListPage.tsx` y
`config/AseguradoraFormPage.tsx` sólo pintan `app/src/data/mockData.ts`: el botón "Crear
aseguradora" no guarda nada, la búsqueda filtra un arreglo fijo y la pestaña "Inactivas" está
vacía por construcción. Este cambio respalda ambas pantallas con modelo, reglas y API reales, y es
la primera pantalla conectada al API (paso 8.3 de la guía): deja el patrón para el resto.

## What Changes

- **App nueva `apps/catalogos`** en el backend, con el modelo `Aseguradora` (hereda de
  `ModeloAuditable`): identificación, contacto, código de intermediario, cuenta bancaria, link de
  pago, los cuatro porcentajes tributarios (`Decimal`, dos decimales, 0–100) y `activa`.
- **NIT normalizado y validado**: se acepta con o sin puntos y guion, se guarda siempre como
  `NNN.NNN.NNN-D`, se verifica el dígito de verificación (algoritmo DIAN) y es único.
- **Endpoints** `GET/POST /api/aseguradoras`, `GET/PUT /api/aseguradoras/{id}` y
  `PATCH /api/aseguradoras/{id}/estado`. Leer exige sesión; crear, editar y cambiar estado exigen
  rol Administrador. Cada alta, edición y cambio de estado deja un evento en la `Bitacora`.
- **Inactivación protegida**: no se inactiva una aseguradora con pólizas vigentes. Como las pólizas
  llegan en HU-014, el conteo es un punto de extensión (`contar_polizas_vigentes`) que hoy
  devuelve 0.
- **Frontend**: módulo `app/src/api/aseguradoras.ts`; el listado consulta el API (búsqueda por
  nombre o NIT, pestañas Activas/Inactivas con conteo real, conteo de ramos) y el formulario crea y
  edita (`/configuracion/aseguradoras/nueva?id=<id>`), con errores por campo y botón de
  activar/inactivar.
- **Semilla** `apps/catalogos/seed.py` con las diez aseguradoras del prototipo.

## Capabilities

### New Capabilities
- `aseguradoras`: registro, consulta, edición, búsqueda y activación/inactivación de las
  aseguradoras con las que opera la agencia, con sus datos tributarios.

### Modified Capabilities
<!-- Ninguna. -->

## Impact

**Código nuevo**
- `api/apps/catalogos/` (`models.py`, `nit.py`, `schemas.py`, `services.py`, `api.py`, `seed.py`,
  `migrations/`, `tests/`).
- `app/src/api/aseguradoras.ts` y sus pruebas.
- `e2e/specs/hu-004-aseguradoras.spec.ts`.

**Código modificado (aditivo)**
- `api/config/settings/base.py`: `apps.catalogos` en `INSTALLED_APPS`.
- `api/config/api.py`: monta el router en `/api/aseguradoras`.
- `app/src/pages/config/AseguradorasListPage.tsx` y `AseguradoraFormPage.tsx`: del mock al API.
- `app/src/styles/global.css`: estado de error de `.hint` / `.inp` (dos reglas, sólo tokens).
- `api/apps/core/tests/test_seed.py`: la aserción del resumen deja de suponer que `usuarios` es la
  única app con semilla.

**No se toca**
- `App.tsx` (lo trabaja HU-002 en paralelo): por eso la edición reutiliza la ruta `nueva` con
  `?id=` en lugar de abrir `/:id/editar`.
- Los selectores de aseguradora de la creación de póliza (HU-014) siguen con datos simulados; el
  API ya ofrece `?activa=true` para ellos (RN-3).

**Dependencias nuevas**: ninguna.
