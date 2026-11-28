## Context

- HU-005 design D1 dejó el ramo principal como `TextChoices` de ocho valores, con la nota de que
  era una decisión abierta. `Ramo.ramo_principal` es texto y la unicidad
  `ramo_principal_subramo_unico` es (`ramo_principal`, `Lower(subramo)`).
- HU-013 design D5 fijó `RAMOS_CON_BENEFICIARIO_ONEROSO` en `apps/polizas/services.py` como
  provisional "hasta que el ramo tenga su propio atributo".
- HU-006 dejó `CatalogoSimple` (nombre + `nombre_normalizado` único + activo + auditoría), un
  servicio y un router genéricos y la pantalla común `CatalogoSimple.tsx`, con el punto de
  extensión `apps.parametros.usos` para bloquear el borrado de elementos en uso.
- La importación (`apps/importacion/ramos.py`) traducía las 24 líneas del sistema anterior a las
  ocho con `PRINCIPALES` y `PREFIJOS_SUBRAMO`.

## Goals / Non-Goals

**Goals:** líneas de negocio reales y configurables; la regla del beneficiario oneroso como
configuración por línea; conversión segura de los datos existentes; respuesta del API estable.

**Non-Goals:** jerarquías de más de dos niveles, mover ramos entre líneas en bloque, reglas de
IVA o comisión por línea (siguen en el ramo), fusionar líneas duplicadas.

## Decisions

### D13 — `RamoPrincipal` como catálogo simple dentro de `catalogos`

`RamoPrincipal(CatalogoSimple)` vive en `apps/catalogos/models.py` (junto al `Ramo` que lo
referencia) y hereda de la base abstracta de HU-006: nombre ≤ 120, `nombre_normalizado` único
(sin mayúsculas, acentos ni espacios sobrantes), `activo` y las cuatro columnas de auditoría.
Campo propio: `admite_beneficiario_oneroso` (`False` por omisión). `Ramo.ramo_principal` es
`ForeignKey(RamoPrincipal, PROTECT, related_name="ramos")`; el orden del listado pasa a
`ramo_principal__nombre, subramo, id`.

Se descartó un modelo independiente con su propio CRUD: duplicaba la normalización, los
mensajes, la bitácora y la pantalla que ya resuelve el catálogo simple.

### D14 — Migración en tres pasos

- `0004_ramoprincipal`: quita la restricción de unicidad, crea `RamoPrincipal` y una llave
  temporal nula `ramo_principal_nuevo`.
- `0005_ramos_principales_datos` (`RunPython`): crea (si faltan) las ocho líneas del prototipo
  con su marca de oneroso (Autos/Vehículos y Cumplimiento encendidas) y enlaza cada ramo con la
  línea de su texto por nombre normalizado; un texto fuera de la lista se conserva como línea
  propia y un texto vacío va a "Sin ramo principal". La reversa devuelve el nombre al texto.
- `0006_ramo_principal_fk`: borra el texto, renombra la llave a `ramo_principal`, la vuelve
  obligatoria y recrea la unicidad `(ramo_principal, Lower(subramo))` con el mismo nombre.

Cada migración es su propia transacción: en PostgreSQL el `UPDATE` de los datos no comparte
transacción con el `ALTER` de la tabla. La restricción se quita en 0004 (y no en 0006) y el texto
recibe valor por omisión antes de borrarse para que la reversa funcione en tablas con filas.

### D15 — API: mismo contrato de los catálogos simples, permisos de los ramos

`/api/parametros/ramos-principales` (GET, POST, PUT, PATCH estado, DELETE) se genera con el
mismo `_router_de` de HU-006; `Catalogo` gana el campo `permiso` (`"parametros"` por omisión,
`"ramos"` aquí), así que consultar es `ramos.ver` y escribir `ramos.gestionar`. La salida agrega
`admite_beneficiario_oneroso` y `ramos` (cuántos ramos usan la línea, anotado en el listado con
el nuevo gancho `CatalogoSimple.anotar_listado`). El contador de usos
(`registrar_contador_de_uso(RamoPrincipal, …)` en `CatalogosConfig.ready`) hace que eliminar una
línea con ramos responda `409 en_uso`. Inactivarla siempre se permite (convención de los
catálogos): sus ramos siguen funcionando y la línea deja de ofrecerse en ramos nuevos; la
pantalla advierte cuántos ramos la usan antes de guardar.

### D16 — El ramo elige su línea por id; la salida sigue siendo texto

`RamoIn.ramo_principal_id` es lo que envía el formulario; por compatibilidad (pruebas, scripts y
clientes del API anteriores) también se acepta el nombre en `ramo_principal`, resuelto sin
mayúsculas ni acentos. Si llegan los dos manda el id. Errores `422` en el campo `ramo_principal`
(el que pinta el formulario): obligatorio, inexistente o inactivo; un ramo que ya tenía la línea
la conserva aunque se haya inactivado (igual que las aseguradoras de sus comisiones).
`RamoOut` conserva `ramo_principal` como el nombre y agrega `ramo_principal_id`, así que el
listado de ramos, el asistente de pólizas, el tablero, la búsqueda, las exportaciones y los
nombres de póliza (`nombre_ramo`) no cambian de forma. Las consultas que muestran el nombre usan
`select_related("ramo__ramo_principal")` para no consultar por fila.

### D17 — Beneficiario oneroso por línea

`polizas.services.beneficiario_aplica(ramo)` devuelve
`ramo.ramo_principal.admite_beneficiario_oneroso`. La migración y la semilla dejan encendidas
Autos/Vehículos y Cumplimiento, así que el comportamiento de HU-013 no cambia hasta que el
administrador cambie la marca.

### D18 — Importación 1:1

Cada RAMO PRINCIPAL del origen es un ramo principal: se busca por nombre normalizado y, si no
existe, se crea activo con el nombre en mayúsculas iniciales (`nombre_legible`: «AUTOS/VEHÍCULOS»
→ «Autos/Vehículos», conectores en minúscula, siglas como ARL o PYME en mayúsculas; un texto que
ya mezcla mayúsculas se respeta). Una línea creada admite beneficiario oneroso si su nombre
normalizado contiene `auto`, `vehiculo` o `cumplimiento`; una existente no se modifica. El
subramo conserva el texto del origen y la llave natural del ramo es (línea normalizada, subramo
normalizado). El reporte anota cada línea creada con su marca (incidencia `info`) y el resumen
lista las que admiten beneficiario oneroso. `--limpiar` borra los ramos principales después de
los ramos, porque la importación los reconstruye desde el origen.

## Risks / Trade-offs

- [Líneas casi iguales escritas distinto en el origen] → quedan como líneas separadas; el
  administrador puede renombrar o inactivar desde Configuración.
- [La marca de oneroso inferida por nombre puede no ser la que quiere el negocio] → se reporta
  por línea y se corrige en Configuración sin tocar código.
- [Clientes del API que enviaban el nombre] → se sigue aceptando (D16).

## Migration Plan

`migrate` en cada base (desarrollo, demostración, migrada y E2E). La base migrada se reimporta con
`importar_excel --limpiar --aplicar` para reemplazar las ocho líneas forzadas por las del origen.
Rollback: `migrate catalogos 0003` devuelve el texto (los nombres de líneas nuevas que no estaban
en la lista fija quedan como texto libre).

## Open Questions

Ninguna.
