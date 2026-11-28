## 1. Backend

- [x] 1.1 `RamoPrincipal(CatalogoSimple)` con `admite_beneficiario_oneroso` y `Ramo.ramo_principal` como llave foránea (D13)
- [x] 1.2 Migraciones `catalogos/0004`–`0006`: esquema, datos (ocho líneas y enlace de cada ramo) y llave obligatoria con la unicidad recreada; reversibles (D14)
- [x] 1.3 `/api/parametros/ramos-principales` con permisos `ramos.ver`/`ramos.gestionar`, conteo de ramos y bloqueo del borrado en uso (D15)
- [x] 1.4 `RamoIn.ramo_principal_id` (y el nombre por compatibilidad), `RamoOut.ramo_principal_id` y nombre en texto; línea inactiva sólo para ramos existentes (D16)
- [x] 1.5 `beneficiario_aplica` lee la marca del ramo principal; se elimina `RAMOS_CON_BENEFICIARIO_ONEROSO` (D17)
- [x] 1.6 Lecturas del nombre: `nombre_ramo`, cartera por ramo, bandeja, búsqueda de ramos, exportaciones, notificaciones, clientes y semillas
- [x] 1.7 Importación 1:1 de los ramos principales, marca de oneroso inferida y reportada, `--limpiar` (D18)
- [x] 1.8 Pruebas pytest: modelo, migración (ida y vuelta), API, permisos, regla del beneficiario, importación

## 2. Frontend

- [x] 2.1 `RamosPrincipalesPage` sobre `CatalogoSimple` (marca de oneroso, conteo de ramos, aviso al inactivar) y su tarjeta y ruta en Configuración
- [x] 2.2 El formulario de ramo lista los ramos principales activos del API y envía el id
- [x] 2.3 Pruebas Vitest de la pantalla nueva y del formulario de ramo

## 3. Cierre

- [x] 3.1 `e2e/specs/hu-005-ramos.spec.ts`: escenarios nuevos del ramo principal configurable y ajustes de las pruebas que eligen una línea
- [x] 3.2 Documento de HU-005 actualizado
- [x] 3.3 Gate completo
- [x] 3.4 Reimportar la base migrada con las líneas reales
- [x] 3.5 Archivar el cambio y fusionar las specs
