# HU-005 — Ramo principal como catálogo configurable

## Why

El ramo principal de un ramo era una lista fija de ocho líneas tomada del prototipo
(`Ramo.Principal`, design D1 de HU-005: Autos/Vehículos, Cumplimiento, Responsabilidad Civil,
Vida, Salud, Transporte, Todo Riesgo y Manejo). El sistema anterior de la agencia trabaja con 24
líneas, así que la importación desde Excel tenía que forzar cada una en alguna de las ocho
(HOGAR y PYME → Todo Riesgo, ARL y Viajes → Salud…) y la cartera por ramo, la búsqueda, las
exportaciones y los nombres de las pólizas mostraban líneas que no son las del negocio.

Además, la regla de qué ramos piden beneficiario oneroso (HU-013 CA-4) vivía fija en el código
(`RAMOS_CON_BENEFICIARIO_ONEROSO = {Autos/Vehículos, Cumplimiento}`), marcada como decisión de
producto pendiente ("debería ser una configuración").

## What Changes

- Nuevo catálogo **Ramos principales** (`catalogos.RamoPrincipal`): nombre único sin distinguir
  mayúsculas, acentos ni espacios sobrantes, marca de activo, auditoría y la marca
  **"Admite beneficiario oneroso"**. Se administra en Configuración con el patrón de los catálogos
  simples de HU-006 (`/api/parametros/ramos-principales`) y los permisos de los ramos
  (`ramos.ver` para consultar, `ramos.gestionar` para escribir).
- `Ramo.ramo_principal` pasa de texto con opciones fijas a llave foránea obligatoria
  (`PROTECT`) al catálogo. La unicidad ramo principal + subramo sin distinguir mayúsculas se
  conserva en la base.
- Migración en tres pasos (esquema → datos → esquema) que siembra las ocho líneas (con
  beneficiario oneroso en Autos/Vehículos y Cumplimiento) y enlaza cada ramo con la línea de su
  texto, en cualquier base (nueva, demostración, migrada). Es reversible.
- El beneficiario oneroso de una póliza aplica según la marca del ramo principal de su ramo; se
  elimina `RAMOS_CON_BENEFICIARIO_ONEROSO`.
- `RamoIn` recibe `ramo_principal_id` (y, por compatibilidad, el nombre en `ramo_principal`);
  `RamoOut` agrega `ramo_principal_id` y conserva `ramo_principal` como el nombre en texto. Un ramo
  nuevo no puede usar una línea inactiva; uno existente conserva la suya aunque se inactive.
- El formulario de ramo lee las líneas activas del API en lugar de la lista fija del frontend.
- Una línea con ramos no se elimina (`409 en_uso`); inactivarla está permitido y la pantalla
  advierte cuántos ramos la usan.
- Importación (`importar_excel`): cada RAMO PRINCIPAL del origen se lleva 1:1 a un ramo principal
  (se reutiliza el existente por nombre normalizado o se crea con mayúsculas iniciales). Se
  elimina la tabla de equivalencias 24 → 8. Las líneas creadas admiten beneficiario oneroso si su
  nombre habla de autos, vehículos o cumplimiento, y el reporte lo anota. `--limpiar` borra
  también los ramos principales.

## Capabilities

### New Capabilities
<!-- Ninguna: el catálogo de ramos principales se especifica dentro de `ramos`. -->

### Modified Capabilities
- `ramos`: el ramo principal sale de un catálogo configurable; nuevas reglas del catálogo y de su
  marca de beneficiario oneroso.
- `polizas`: el bloque del beneficiario oneroso depende de la marca del ramo principal.

## Impact

- Backend: `apps/catalogos` (modelo, migraciones 0004–0006, servicios, esquemas, semilla),
  `apps/parametros` (router y servicio comunes), `apps/polizas` (regla del beneficiario,
  `nombre_ramo`, semilla), `apps/tablero` (cartera por ramo), `apps/clientes`,
  `apps/exportaciones`, `apps/notificaciones` (consultas), `apps/importacion`.
- Frontend: `api/ramos.ts`, `api/parametros.ts`, `RamoFormPage`, `CatalogoSimple`, nueva
  `RamosPrincipalesPage` y su tarjeta en Configuración.
- Datos: las bases existentes se convierten con la migración; la base migrada se reimporta para
  tener las 24 líneas reales.
