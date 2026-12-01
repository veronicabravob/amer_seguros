# HU-045 — Cancelar una póliza vigente con motivo y observación

## Why

AMER pidió el 30-nov: «En las pólizas ya creadas, en la opción que están vigentes colocar otra
opción que se pueda poner cancelada y que se pueda colocar como una observación de motivo». Hoy el
ciclo de vida `Cancelada` existe y varias partes ya lo respetan (anexos, renovación, cuotas que no
se cobran, cartera, tablero, avisos), pero no hay forma de cancelar una póliza desde la aplicación:
sólo llega así desde la importación del sistema anterior, sin fecha, motivo ni responsable.

## What Changes

- Acción **«Cancelar póliza»** en el detalle de una póliza en vigor (estado Vigente y no vencida),
  para quien tiene el permiso nuevo `polizas.cancelar` (propuesta: sólo Administrador). Diálogo con
  fecha de cancelación (por omisión hoy; ni futura ni anterior al inicio de la vigencia), motivo del
  catálogo (sólo los activos marcados «Cancelación») y observación obligatoria. Si el catálogo no
  tiene motivos de cancelación, el diálogo lo dice y enlaza a Configuración › Motivos.
- La póliza guarda estado Cancelada, fecha, motivo, observación, quién y cuándo; queda en el
  historial como cambio de estado. No se puede revertir en esta HU.
- El detalle de una póliza cancelada muestra un aviso con la fecha, el motivo, la observación y
  quién la canceló.
- El listado de pólizas gana el chip **«Canceladas»** con su contador.
- Efectos (reglas ya existentes que ahora se alcanzan desde la aplicación): las cuotas pendientes
  dejan de cobrarse, los pagos registrados se conservan, no se puede renovar ni registrar anexos.
- Un motivo usado en una cancelación ya no se puede eliminar, sólo inactivar.

## Capabilities

### New Capabilities

- `cancelacion-polizas`: cancelar una póliza en vigor con fecha, motivo y observación, sus
  validaciones, sus efectos y cómo se muestra.

### Modified Capabilities

- `polizas`: el chip «Canceladas» en el filtro por estado.
- `control-acceso`: la acción `polizas.cancelar` en la matriz de permisos.

## Impact

- `api/apps/polizas`: `models.py` (campos de la cancelación, migración `0015`), `cancelacion.py`
  (servicio nuevo), `api.py` (`POST /{id}/cancelar`), `services.py` (detalle y chip), `schemas.py`,
  `apps.py` (contador de uso del motivo).
- `api/apps/usuarios/permisos.py`: `polizas.cancelar`.
- `app/src/api/{polizas,sesion}.ts`, `PolizaDetailPage.tsx` (botón, aviso), diálogo nuevo
  `CancelarPolizaDialogo.tsx`, `PolizasListPage.tsx` (chip).
