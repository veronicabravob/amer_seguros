# HU-044 / HU-045 — Ajustes con las respuestas de AMER (30-nov)

## Why

AMER respondió las preguntas abiertas de HU-044 y HU-045:

- El mismo número de póliza **sí puede repetirse entre aseguradoras distintas**; en la misma
  aseguradora es muy poco probable. La regla «único en toda la agencia» bloqueaba casos válidos.
- La línea **Cumplimiento** debe exigir el **contrato**, y una renovación de cumplimiento es sobre el
  mismo contrato.
- Al cancelar, la aseguradora devuelve al cliente la **prima no causada a prorrata** y la agencia
  suele devolver la comisión de esa prima.
- Sí se necesita **revertir** una cancelación: se cancela por no pago, el cliente paga y la
  aseguradora reactiva la póliza.
- Cancelan el Administrador y el «perfil técnico», un rol que hoy no existe (se está preguntando).

## What Changes

- **Número de póliza**: único por aseguradora. Misma aseguradora → bloquea (aviso y enlace «Ir a
  la póliza para subir los anexos»); otra aseguradora → sólo advierte; sin aseguradora → avisa y
  se valida otra vez al elegirla. `409 numero_duplicado` sólo en la misma aseguradora.
- **Contrato en Cumplimiento**: migración de datos idempotente y reversible que agrega el Contrato a
  los documentos exigidos de la línea Cumplimiento (si existe).
- **Renovación**: el contrato de la póliza anterior se copia a la renovación (y cumple el exigido)
  salvo que se cargue otro.
- **Devolución a prorrata**: el diálogo de cancelar muestra días de vigencia, causados y no
  causados, prima neta e IVA no causados y el total sugerido (sin gastos de expedición); el valor se
  puede editar y se guarda; el ajuste de comisión se calcula y guarda, visible sólo con
  `comisiones.ver`. No se integra aún a las comisiones por cobrar (HU-036).
- **Reactivar póliza**: acción en una póliza Cancelada con fecha y observación; vuelve a Vigente,
  las cuotas pendientes vuelven a cobrarse y la cancelación queda en el historial con su devolución
  anulada. La cancelación pasa a un historial (`CancelacionPoliza`) en lugar de campos de la póliza.
- **Permiso**: `polizas.cancelar` sigue sólo para el Administrador (reactivar usa el mismo); el
  «perfil técnico» queda como pregunta abierta.

## Capabilities

### New Capabilities

_(ninguna)_

### Modified Capabilities

- `emision-polizas`: número único por aseguradora con advertencia entre aseguradoras.
- `documentos-obligatorios`: Cumplimiento exige el contrato; la renovación copia el contrato.
- `cancelacion-polizas`: devolución a prorrata, ajuste de comisión y reactivación.

## Impact

- `api/apps/polizas`: `emision.py`, `documentos.py`, `cancelacion.py`, `models.py`
  (`CancelacionPoliza`), migración `0016_historial_de_cancelaciones` (pasa los datos de 0015 al
  historial y quita los campos de la póliza), `api.py` (`GET /{id}/cancelacion/propuesta`,
  `POST /{id}/reactivar`), `schemas.py`, `services.py`, `apps.py`.
- `api/apps/catalogos/migrations/0010_contrato_en_cumplimiento.py`.
- `app/src`: `api/{emision,polizas,expediente}.ts`, `PolizaCreatePage.tsx`,
  `DocumentosObligatorios.tsx`, `CancelarPolizaDialogo.tsx`, `ReactivarPolizaDialogo.tsx` (nuevo),
  `PolizaDetailPage.tsx`.
