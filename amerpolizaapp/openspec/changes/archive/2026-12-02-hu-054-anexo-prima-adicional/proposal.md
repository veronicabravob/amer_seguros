# HU-054 — La prima del anexo es un valor adicional y cuenta en la producción del mes

## Why

AMER pidió el 02-dic que la prima neta que se digita en un anexo sea un valor **adicional** a la
póliza inicial, con su propia fecha de expedición y de inicio, y que cuente en la producción del
mes en que llegó el anexo (tablero y exportación). Hoy el anexo reemplaza la prima de la póliza y
toda la producción queda en el mes de la póliza inicial.

## What Changes

- **BREAKING (API)** `POST /api/polizas/{id}/anexos`: `prima_neta` es la prima **del anexo**, no la
  nueva de la póliza; nuevos campos obligatorios `fecha_expedicion` y `fecha_inicio` (`fecha` queda
  como sinónimo de `fecha_inicio`) y `tipo_movimiento` (`cobro` por omisión o `devolucion`).
- El anexo se liquida por sí mismo con los porcentajes congelados de la póliza (sin gastos) y guarda
  sus valores con signo; la póliza suma esos valores a los suyos (total vigente = inicial + anexos).
- El total del anexo queda por cobrar: se reparte en las cuotas sin abonos y, si la póliza ya está
  pagada, queda en una cuota que vence 30 días después del inicio del anexo.
- Tablero: primas y comisiones del mes y la serie de doce meses cuentan la prima inicial en el mes
  de la póliza y cada anexo en el mes de su expedición.
- Exportación de pólizas: columnas «Tipo de registro» y «Motivo del anexo»; la póliza con sus
  cifras iniciales y una fila por anexo con sus fechas y cifras, filtradas por la misma fecha.
- Detalle: «Prima inicial», «Anexos (+/−)» y «Prima total» en el resumen; la tabla de anexos con
  las fechas, el tipo y la prima con signo; diálogo con tipo de movimiento y vista previa del IVA.
- Cancelación a prorrata: la prima inicial sobre la vigencia y cada anexo sobre su propio periodo.
- Migración de datos: los anexos existentes pasan a la diferencia (nueva − anterior) sin cambiar
  los totales de las pólizas.

## Capabilities

### New Capabilities

(ninguna)

### Modified Capabilities

- `anexos-poliza`: el anexo lleva prima adicional o devolución, fecha de expedición y de inicio.
- `liquidacion-polizas`: la liquidación por anexo es la del anexo y se suma a la de la póliza.
- `cartera-cuotas`: el total del anexo queda por cobrar aun con la póliza pagada.
- `tablero-indicadores`: producción del mes y serie con los anexos en el mes de su expedición.
- `exportaciones`: filas de anexos en la exportación de pólizas.
- `cancelacion-polizas`: prorrata de cada anexo sobre su propio periodo.

## Impact

- Backend: `apps/polizas` (modelo `Anexo`, `anexos.py`, `cuotas.py`, `cancelacion.py`, detalle,
  esquemas), `apps/tablero/services.py`, `apps/exportaciones`, `apps/importacion/anexos.py`
  (nombre del campo de fecha). Migraciones `polizas/0019` (esquema) y `polizas/0020` (datos).
- Frontend: `api/expediente.ts`, `AnexosTab.tsx`, `PolizaDetailPage.tsx`, `api/polizas.ts`.
- E2E: `hu-027-anexos.spec.ts` (formulario nuevo), `hu-054-anexo-prima-adicional.spec.ts`.
