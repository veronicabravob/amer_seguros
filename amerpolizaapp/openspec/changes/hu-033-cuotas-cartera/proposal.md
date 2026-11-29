# HU-033 — Cuotas y cartera de la póliza (base del módulo Cobros)

## Why

AMER migra de SoftSeguros y necesita un módulo de Cobros: hoy la póliza sólo tiene un saldo
global (HU-029) sin periodicidad, sin cuotas ni fechas de vencimiento, así que nadie sabe qué cuota
está vencida, cuánto se debe a la fecha ni quién recibió cada pago (AMER o la aseguradora). Las
HU-034 a HU-037 (recibos y caja, por pagar a aseguradoras, comisiones por cobrar, liquidación de
vendedores por lo pagado) se construyen encima de este modelo.

## What Changes

- **Periodicidad de pago** en la póliza: Única (contado), Anual, Semestral, Trimestral, Bimestral
  o Mensual. Se elige al emitir (paso 3 del asistente), se hereda al renovar y se puede cambiar
  desde la cartera de una póliza editable.
- **Plan de cuotas** (`Cuota`): número, vencimiento, valor, valor pagado; saldo y estado
  (Pendiente, Parcial, Vencida, Pagada) derivados. Se genera al emitir, renovar (también por los
  endpoints multipart de HU-032), importar y sembrar; la suma es exactamente el total a pagar
  (redondeo al peso, residuo en la última cuota).
- **Regeneración segura**: si cambia el total (anexo de HU-027) o la periodicidad, sólo se
  rehacen las cuotas sin abonos; las pagadas o con abonos no se tocan.
- **Pagos aplicados a cuotas** (HU-029 extendido): cada pago registra quién lo recibió (AMER o
  la aseguradora directamente) y el medio de pago, y se aplica a las cuotas más antiguas o a una
  cuota elegida. Sigue rigiendo RN-3 (pago ≤ saldo). Los pagos anteriores quedan con quién
  recibió "Sin dato".
- **Cartera en la póliza**: la pestaña de cobro pasa a "Cartera y cobro" con la tabla de cuotas,
  totales y los pagos con quién los recibió; el estado "En mora" también se da por cuota vencida.
- **Menú Cobros** (sección nueva, visible con `cobros.ver`) con la página **Por cobrar**: cuotas
  con saldo de todas las pólizas no canceladas, búsqueda, filtros (aseguradora, estado,
  vencimiento, vendedor), contadores, totales, paginación y enlace a la póliza.
- **Importación**: `PERIODICIDAD DEL PAGO` pasa a la póliza y se generan sus cuotas; `ESTADO
  CARTERA` no inventa pagos (todas las cuotas quedan pendientes). Comando `generar_cuotas`
  (simulación por omisión, `--aplicar`) para completar bases ya importadas sin reimportar.
- **Bandeja y avisos**: la bandeja "Requiere tu atención" muestra como cobro las pólizas con
  cuotas vencidas a quien gestiona cobros; el aviso "cobro por vencer" (HU-026) queda conectado a
  las cuotas, apagado por omisión hasta que se configure su ventana.
- Diseño del modelo de datos de toda la épica Cobros (HU-034 a HU-037) en `design.md`.

## Capabilities

### New Capabilities
- `cartera-cuotas`: periodicidad, plan de cuotas, regeneración, estado de cuota, aplicación de
  pagos, cartera en la póliza, importación y completado de bases existentes.
- `cobros-por-cobrar`: sección Cobros del menú y listado global de cuotas por cobrar.

### Modified Capabilities
- `bitacora-cobro`: el pago registra quién lo recibió y el medio y se aplica a cuotas; el estado
  "En mora" incluye cuotas vencidas; la bandeja recibe las pólizas con cuotas vencidas.
- `navegacion`: nueva sección Cobros en el grupo Operación y en `permisos`.
- `control-acceso`: Administrador, Asesor comercial y Cobros ven la sección Cobros.
- `notificaciones-cliente`: el aviso de cobro por vencer se arma con las cuotas.

## Impact

- API: modelos `Cuota` y `AplicacionPago`, campos nuevos en `Poliza` y `PagoCobro` (migración
  reversible), `apps/polizas/cuotas.py`, `apps/cobros/` (listado), `PUT
  /api/polizas/{id}/periodicidad`, `GET /api/cobros/por-cobrar`, `GET/POST` de cobros ampliados,
  comando `generar_cuotas`, importador, semilla, tablero y notificaciones.
- SPA: `CobrosTab.tsx` (cartera), `PorCobrarPage.tsx`, menú y rutas, asistente de emisión.
- Pruebas: pytest, Vitest y `e2e/specs/hu-033-cuotas-cartera.spec.ts`; ajustes en HU-002, HU-020
  y HU-029 por la sección nueva y la pestaña renombrada.
