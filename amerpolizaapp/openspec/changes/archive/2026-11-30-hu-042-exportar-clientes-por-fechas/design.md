# Diseño — HU-042 (ampliación) exportar clientes por fechas

## Context

El cambio archivado `2026-11-30-hu-042-exportar-por-fechas` (D1–D8) agregó el rango a la
exportación de pólizas: `filtros.desde`, `filtros.hasta` y `filtros.fecha`, separados por
`services.separar_rango` y aplicados con `Rango.aplicar`. El cliente hereda de `ModeloAuditable`
y su única fecha de creación es `creado_en` (`DateTimeField`, con `USE_TZ` y zona
`America/Bogota`). La importación del sistema anterior conserva la fecha de creación original con
`fijar_creado_en`.

## Goals / Non-Goals

**Goals:** el mismo rango en la exportación de clientes, con las mismas validaciones, nombre de
archivo y auditoría.

**Non-Goals:** filtrar el listado en pantalla por fechas; otras fechas del cliente.

## Decisions

### D9 — Clientes por fecha de alta (`creado_en`, día de Colombia)

- Las fechas permitidas se declaran por módulo: pólizas `expedicion` (por omisión) e `inicio`;
  clientes sólo `alta`. Una fecha de otro módulo es 422 en `fecha`.
- `alta` filtra `creado_en__date` (Django lo convierte con la zona actual, Colombia): un cliente
  creado a las 00:30 del 1 de noviembre en Colombia (05:30 UTC) cuenta en noviembre aunque en UTC
  sea otra hora, y uno de las 21:00 del 30 cuenta el 30 (en UTC ya sería el 1 de diciembre).
- Se descartaron: la fecha de nacimiento (no es una fecha de alta) y la fecha en que pasó de
  Prospecto a Cliente (no se guarda; sólo queda en la bitácora). `actualizado_en` cambia con
  cualquier edición y no sirve para cifras.
- La exportación de clientes agrega «Fecha de alta» al final (la columna con la que se filtra,
  como «Fecha de expedición» en pólizas). En el listado en pantalla no se agrega (D5).
- Nombre: `clientes-alta-<desde>-a-<hasta>`, `clientes-alta-desde-…`, `clientes-alta-hasta-…`.
- El diálogo muestra «Exportar por» deshabilitado con su única opción («Fecha de alta del
  cliente»), para que el formulario se lea igual en ambos listados.
