## Context

`documentos.py` (HU-032) decide qué pide la emisión (`requeridos`, `verificar`) y qué le falta a
una póliza (`pendientes`, `pendientes_por_poliza`, `condicion_pendientes` para el filtro del
listado). La cédula se daba por cumplida sólo con un `ArchivoCliente` de tipo cédula en la ficha;
la que se carga con la póliza es un `ArchivoPoliza` de esa póliza.

## Goals / Non-Goals

**Goals:** que la cédula entregada una vez por un cliente sirva para todas sus pólizas, también las
ya registradas, sin migración de datos y sin consultas por póliza.

**Non-Goals:** reutilizar la tarjeta de propiedad o el contrato entre pólizas (pregunta abierta);
pedir la cédula del asegurado.

## Decisions

### D1 — Regla dinámica: ficha o cualquier póliza del tomador

La cédula del tomador está entregada si existe un `ArchivoCliente` cédula no eliminado del cliente
**o** un `ArchivoPoliza` cédula no eliminado de una póliza cuyo tomador es el cliente. Se calcula
siempre (no se guarda), así las pólizas ya registradas se corrigen solas y no hace falta migración.
Se descartó guardar una marca en el cliente: habría que mantenerla al eliminar archivos.

- `requeridos`: la cédula sale con `origen = cliente` (ficha), `poliza_anterior` (renovación, se
  copia como hoy) u `otra_poliza` (otra póliza del tomador), en ese orden.
- `pendientes` y `pendientes_por_poliza`: el conjunto de clientes con cédula se arma con dos
  consultas (`ArchivoCliente` y `ArchivoPoliza` por `poliza__cliente_id__in`), sin N+1.
- `condicion_pendientes`: un segundo `Exists` sobre `ArchivoPoliza` con
  `poliza__cliente = OuterRef("cliente")`.

### D2 — Copia a la ficha al cargarla

Cuando se carga una cédula con una póliza (emisión, renovación o pestaña Archivos) y la ficha del
tomador no tiene cédula, se guarda además una **copia** (`adjuntos.copiar`, nuevo archivo en disco)
como `ArchivoCliente` de tipo cédula, con su evento en la actividad del cliente. Se copia en vez de
referenciar porque `ArchivoCliente` y `ArchivoPoliza` son tablas distintas con su propia eliminación
lógica; una referencia compartida haría que eliminar en un lado borrara en el otro. Con la copia,
cada archivo se elimina por su lado y, por D1, la cédula sigue contando mientras quede una. Corre
dentro de `adjuntos.atomico()`: si la emisión falla, la copia tampoco queda en disco.

### D3 — Comando para las fichas existentes

`manage.py copiar_cedulas_a_ficha [--aplicar]`: por cada cliente sin cédula en la ficha que tiene
una en sus pólizas, copia la más reciente. Por omisión sólo informa cuántas copiaría. No es
necesario para la regla (D1); sólo completa las fichas. No se ejecuta sobre datos reales en este
cambio.

### D4 — Renovación: la ficha sigue primero

Se conserva el orden de HU-032 D5 (ficha → póliza anterior). Como la emisión ahora deja la cédula
en la ficha (D2), la renovación de una póliza emitida desde HU-057 ya no copia la cédula a su
expediente: cuenta desde la ficha. Se ajusta el escenario «Renovación con los documentos de la
anterior» de `documentos-obligatorios`.

## Risks / Trade-offs

- [Una cédula equivocada cargada en una póliza cuenta para todas las del cliente] → se corrige
  eliminando el archivo (en la póliza y, si se copió, en la ficha).
- [Cambio de tomador de una póliza (HU-056)] → la regla mira el tomador actual; la cédula del
  anterior queda en la póliza y cuenta para el tomador nuevo mientras siga ahí (es un archivo de la
  póliza). Se documenta; corregirlo es eliminar el archivo.

## Migration Plan

Sin migraciones. Desplegar y, si AMER quiere las fichas completas, correr el comando con
`--aplicar`.

## Open Questions

Ver `docs/hu/HU-057-cedula-una-vez.md`.
