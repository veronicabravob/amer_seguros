# HU-038 — Tablero renovado

## Why

La agencia revisó el tablero (`/dashboard`) y lo rechazó: «tiene una lista que lo alarga y no
muestra información interesante». La bandeja «Requiere tu atención» (HU-022) apila hasta diez
pólizas, empuja todo hacia abajo y repite lo que ya está en el listado de pólizas; los indicadores
(HU-021) no dicen cuánto se vendió ni cuánto se debe, y la tarjeta «Actividad reciente» tenía
datos fijos del prototipo. Con las cuotas de HU-033 y la liquidación congelada en cada póliza ya
hay datos para un tablero de negocio: producción, comisiones, cartera por edades y renovaciones.

## What Changes

- **Indicadores**: cinco tarjetas compactas — pólizas vigentes (con variación frente al cierre del
  mes anterior), primas emitidas del mes y comisiones del mes (con variación frente al mismo
  periodo del mes anterior), cartera por cobrar con lo vencido resaltado y renovaciones de los
  próximos 30 días con su prima. **BREAKING** para el contrato de `GET /api/dashboard/kpis`.
- **Producción de doce meses**: primas y comisiones emitidas por mes, con lectura del mes señalado.
- **Renovaciones**: próximos 30/60/90 días (pólizas y prima) y, de los vencimientos de los últimos
  90 días, cuántos se renovaron, cuántos siguen sin renovar y cuántos se marcaron no renovables.
- **Cartera por edades**: saldo al día, 1–30, 31–60 y más de 60 días de mora.
- **Composición de la cartera vigente**: por aseguradora, por ramo principal y, sólo para quien ve
  toda la agencia, por vendedor (los cinco primeros y «Otros»).
- **«Para hoy»** reemplaza la bandeja: conteos con enlace al listado filtrado (vencidas, por
  vencer, cuotas vencidas) y, como máximo, tres compromisos de cobro del día.
- **Un solo endpoint** `GET /api/dashboard/resumen` con todos los bloques; se eliminan
  `/dashboard/kpis`, `/dashboard/atencion`, `/dashboard/produccion` y `/dashboard/cartera-ramo`.
- Se elimina la tarjeta «Actividad reciente» (datos fijos) y la bandeja larga.
- El marco de la aplicación se adapta a pantallas angostas (barra lateral de iconos desde 720 px)
  para que el tablero se lea en 390 px.

## Capabilities

### New Capabilities

(ninguna)

### Modified Capabilities

- `tablero-indicadores`: nuevos indicadores, producción de doce meses con comisiones,
  renovaciones, cartera por edades, composición de la cartera, estados vacíos y tamaño de página.
- `bandeja-atencion`: la bandeja de diez filas pasa a ser el resumen «Para hoy».
- `bitacora-cobro`: el cobro pendiente aparece en «Para hoy» (compromisos del día y cuotas
  vencidas), no como fila de la bandeja.

## Impact

- Backend: `apps/tablero` (servicios, esquemas, API y pruebas reescritos); referencias en
  `apps/polizas/cobros.py` y en el inventario de permisos de endpoints.
- Frontend: `DashboardPage`, `api/tablero.ts`, estilos del tablero en `global.css` y una regla
  responsive del marco.
- E2E: `hu-038-tablero-renovado.spec.ts` sustituye a las de HU-021, HU-022 y HU-023; se ajustan
  HU-029 y HU-033.
- Sin migraciones ni dependencias nuevas.
