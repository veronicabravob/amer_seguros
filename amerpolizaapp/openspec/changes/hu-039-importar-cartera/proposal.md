# HU-039 — Importar la cartera por cobrar del sistema anterior

## Why

HU-033 generó las cuotas de todas las pólizas importadas desde su periodicidad y sin pagos (el
origen decía «Sin pagos Asignados»), así que Por cobrar muestra casi toda la producción como
deuda: 1.899 cuotas de 1.072 pólizas, unos $ 3.962 millones. El cliente dice que eso no es su
cartera y exportó del sistema anterior el listado real «Por cobrar»: 75 cuotas de 53 pólizas por
$ 154.906.449,81. La aplicación debe arrancar con esa cartera.

## What Changes

- Comando `python manage.py importar_cartera --origen <xlsx> [--aplicar] [--usuario]` en
  `apps/importacion` (simulación por omisión, resumen impreso, idempotente, una transacción).
- Pólizas del listado: el plan queda de `N` cuotas según `NUMERO DE PAGO n/N` (si hace falta se
  cambia la periodicidad); cada cuota listada debe su `SALDO PENDIENTE OFICINA` y vence en su
  `FECHA LÍMITE DE PAGO`; las demás se dan por pagadas en el sistema anterior. `/0` y los datos
  faltantes se resuelven y se reportan; un total distinto del de la póliza se reporta sin cambiar
  la prima.
- Pólizas importadas que no están en el listado: quedan pagadas en el sistema anterior.
- Lo pagado en el sistema anterior es un `PagoCobro` por póliza con quién recibió «Sin dato»,
  medio «Otro» y la referencia «Pagado en el sistema anterior», aplicado a sus cuotas: no genera
  recibos, deuda con aseguradoras ni comisiones (HU-034 a HU-036).
- Las pólizas creadas en la aplicación y los pagos registrados en ella nunca se tocan.
- Con un listado más nuevo reconcilia (la póliza que sale queda pagada; la que entra vuelve a
  deber). Procedencia por fila en `RegistroImportado` (fuente nueva `cartera`) y eventos en la
  actividad de la póliza «(importado del sistema anterior)».

## Capabilities

### New Capabilities

_(ninguna)_

### Modified Capabilities

- `cartera-cuotas`: requisito nuevo de importación de la cartera por cobrar del sistema anterior.

## Impact

- Código: `apps/importacion/cartera.py`, el comando `importar_cartera`, la opción `cartera` de
  `RegistroImportado.fuente` (migración `importacion.0002`). Sin cambios en `apps/polizas` ni en el
  frontend: usa las funciones públicas de `apps/polizas/cuotas.py`.
- HU-034 a HU-037 deben excluir los pagos del sistema anterior (`recibido_por = sin_dato`;
  `apps.importacion.cartera.pagos_del_sistema_anterior()`), como ya excluyen los `sin_dato`.
