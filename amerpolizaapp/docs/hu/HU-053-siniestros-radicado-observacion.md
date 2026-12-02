# HU-053 — Siniestros: número de radicado y observación de la gestión

|  |  |
|---|---|
| **Épica** | E12 — Ajustes pedidos por AMER (02-dic) |
| **Prioridad** | Should |
| **Depende de** | HU-030 (siniestros e historial), HU-020 (permisos), HU-048 (límites de entrada) |
| **Tipo** | Campos nuevos en el siniestro y en la pestaña Siniestros |

## Historia

**Como** asesora que lleva un siniestro
**quiero** anotar el número de radicado ante la aseguradora y lo que va pasando en la gestión
**para** que cualquiera en la agencia sepa en qué va el reclamo sin preguntar ni buscar correos.

## Pedido textual de AMER (02-dic)

«Siniestros – validar la posibilidad de incluir columna de número de radicado y observación (en
esta para escribir qué ha pasado en la gestión).»

## Contexto

El siniestro (HU-030) tenía fecha de ocurrencia, descripción, valor reclamado y estado con su
traza. El radicado y el seguimiento de la gestión se llevaban por fuera. No existe exportación de
siniestros en la aplicación, así que no hay otro lugar donde agregar las columnas.

## Criterios de aceptación

### CA-1 — Radicado al registrar
**CUANDO** el asesor registra un siniestro
**ENTONCES** puede escribir (opcional) el número de radicado, que se ve en la columna «N.º
radicado»; si no lo tiene aún, la columna muestra «—».

### CA-2 — Columnas en la tabla
**CUANDO** se abre la pestaña Siniestros
**ENTONCES** la tabla muestra «N.º radicado» y «Observación»; la observación larga se recorta a una
línea, con el texto completo al pasar el cursor y con «Ver más».

### CA-3 — Actualizar la gestión
**CUANDO** quien puede editar la póliza abre la gestión del siniestro desde su fila
**ENTONCES** puede cambiar el número de radicado y la observación; al guardar, la fila se actualiza.

### CA-4 — Historial de la gestión
**CUANDO** se cambia el radicado o la observación
**ENTONCES** queda el valor anterior, el nuevo, quién y cuándo en el «Historial de la gestión» del
siniestro y en el historial de la póliza («Siniestro N.º 1: actualizó observación»); reescribir la
observación no borra lo que decía antes.

### CA-5 — Sin permiso
**CUANDO** un usuario sin `polizas.editar` (p. ej. Cobros) abre la gestión
**ENTONCES** ve el radicado, la observación y su historial, pero no puede cambiarlos (el API
responde 403).

## Reglas de negocio

- RN-1 — Radicado: opcional, hasta 40 caracteres, sin espacios repetidos; se puede vaciar.
- RN-2 — Observación: hasta 2000 caracteres; se conservan los saltos de línea.
- RN-3 — Cambiar exige `polizas.editar` sobre la póliza (el Asesor comercial, en las suyas).
- RN-4 — La traza de la gestión no se edita ni se borra (como la traza de estados).
- RN-5 — Un guardado sin cambios no deja traza.

## Datos y API

| Método | Ruta | Cambio |
|---|---|---|
| POST | `/api/polizas/{id}/siniestros` | Acepta `numero_radicado` y `observacion` (opcionales) |
| PATCH | `/api/siniestros/{id}` | `{numero_radicado?, observacion?}` → 200 con el siniestro; 422 por largo; 403 sin permiso |
| GET | `/api/polizas/{id}/siniestros` | `numero_radicado`, `observacion` y `ediciones` (historial de la gestión) |

Migración: `polizas/0020_hu053_radicado_y_observacion_siniestro` (dos columnas vacías por omisión y
la tabla `EdicionSiniestro`).

## Notas de diseño

Ver `openspec/changes/archive/2026-12-02-hu-053-siniestros-radicado-observacion/design.md`. Se
modeló una observación editable (lo último que se sabe, que es lo que cabe en una columna) con su
historial completo, en lugar de una lista de notas. No se agregó una nota al cambiar el estado: el
cambio de estado es un selector inmediato y la observación cubre la necesidad.

## Preguntas abiertas para AMER

1. ¿Prefieren la observación como un registro de notas que sólo se agregan (cada una con fecha y
   autor, como la bitácora de cobro) en lugar de un texto que se reescribe con historial?
2. ¿El número de radicado debe ser obligatorio a partir de algún estado (p. ej. «En proceso»)?
3. ¿Necesitan exportar los siniestros (con radicado y observación) a Excel?
4. ¿Quieren poder escribir una nota al cambiar el estado del siniestro?

## Hecho cuando

- [x] Unitarias: registro con radicado, cambios con traza, sólo lo que llega, vaciar, límites,
  permisos, inmutabilidad, historial y API (`apps/polizas/tests/test_siniestros_gestion_hu053.py`,
  matriz de permisos y esquema → modelo).
- [x] Vitest: columnas, «Ver más», diálogo de gestión, historial y consulta sin permiso
  (`SiniestrosTab.test.tsx`).
- [x] E2E `e2e/specs/hu-053-siniestros-radicado.spec.ts`, un test por escenario.
