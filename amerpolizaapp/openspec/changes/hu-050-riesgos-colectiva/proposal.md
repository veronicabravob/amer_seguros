# HU-050 — Riesgos de la póliza colectiva

## Why

AMER pidió el 02-dic que la póliza colectiva (autos y vida) registre cada riesgo que la compone:
«en este paso 2 se pueda tener una casilla de ingresar riesgos, que tenga para cada uno: Fecha de
ingreso – Placa – Nombre de asegurado – número de identificación – valor de prima neta», que se
puedan retirar con fecha, descargar para informes del cliente, cargar la tarjeta de propiedad de
cada placa, y que «al sumar los diferentes riesgos del paso 2, en el paso 3 traiga todo el valor de
la póliza colectiva». También pidió el tipo de colectivo «Empresarial». Hoy la colectiva sólo
guarda un número de asegurados escrito a mano y el asistente menciona una pestaña «Asegurados» que
no existe.

## What Changes

- Tipo de colectivo **Empresarial**.
- Modelo nuevo de **riesgo** de la póliza colectiva: fecha de ingreso, placa (ramos de vehículos),
  nombre del asegurado, identificación, prima neta, estado Activo/Retirado, fecha y observación del
  retiro, con auditoría. Placa normalizada y única entre los activos de la póliza.
- **Asistente**: con Colectiva, el paso 2 tiene la tabla «Riesgos» (agregar, editar, quitar, conteo
  y total). En ramos de vehículos se exige al menos uno. Con riesgos, el paso 3 muestra la prima
  neta = suma (sólo lectura) y el número de asegurados = cantidad; el backend recalcula ambos al
  emitir y valida cada riesgo (`422` en `riesgos[i].<campo>`). El borrador guarda los riesgos. En la
  colectiva la tarjeta de propiedad no se exige a nivel de póliza: se carga por riesgo.
- **Detalle**: pestaña «Riesgos» (contador de activos) con chips Activos/Retirados/Todos, búsqueda,
  «Agregar riesgo», «Retirar», tarjeta de propiedad por riesgo (archivo de la póliza enlazado al
  riesgo, visible también en Archivos) y «Descargar riesgos» en Excel. Cada movimiento va al
  historial. Agregar o retirar no cambia la prima: se sugiere registrar un anexo.
- **Renovación**: trae los riesgos activos con fecha de ingreso = inicio de la nueva vigencia y
  copia sus tarjetas.
- Se corrige el texto del paso 1 que mencionaba la pestaña «Asegurados».

## Capabilities

### New Capabilities

- `riesgos-poliza-colectiva`: riesgos de la póliza colectiva en la emisión, el detalle, la
  descarga y la renovación.

### Modified Capabilities

- `emision-polizas`: campos de la Colectiva (Empresarial, número de asegurados derivado de los
  riesgos).

## Impact

- `api/apps/polizas`: `models.py` (`RiesgoPoliza`, `ArchivoPoliza.riesgo`, Empresarial; migración
  `0019`), `riesgos.py` (servicio nuevo), `api_riesgos.py` (rutas nuevas), `emision.py`,
  `renovacion.py`, `documentos.py` (la tarjeta no se exige en la colectiva), `historial.py`,
  `services.py` (contador), `schemas.py`.
- `api/apps/catalogos`: `riesgos_con_placa` en el ramo. `api/apps/core/limites.py` y
  `limites_frontend.py` (límites del riesgo, borrador de 256 KB).
- `app/src`: `api/emision.ts`, `api/riesgos.ts` (nuevo), `pages/polizas/RiesgosColectiva.tsx`
  (nuevo, paso 2), `pages/polizas/expediente/RiesgosTab.tsx` (nuevo), `PolizaCreatePage.tsx`,
  `PolizaDetailPage.tsx`, `data/limites.ts`.
