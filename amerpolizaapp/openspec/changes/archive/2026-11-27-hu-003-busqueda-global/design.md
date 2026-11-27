## Context

- `apps.core.busqueda` (E0/E1) normaliza (minúsculas, sin acentos, espacios colapsados) y busca
  con `__contains` sobre columnas ya normalizadas, igual en SQLite y PostgreSQL.
- `Poliza.numero_normalizado` (HU-012) y `Cliente.nombre_normalizado` / `documento_normalizado`
  (HU-008) ya existen. `Aseguradora` no tiene columna normalizada.
- El listado de pólizas (HU-012) ya envía `q` y combina búsqueda, chip y selectores.

## Goals / Non-Goals

**Goals**
- Coincidencia por número, cliente, documento y aseguradora, insensible a mayúsculas y acentos.
- Intersección con los filtros; conteo del encabezado sobre el total filtrado.
- Estado vacío propio de la búsqueda.

**Non-Goals**
- Buscar fuera del listado de pólizas, sugerencias, historial, resaltado o texto libre en
  observaciones o adjuntos.

## Decisions

### D1 — Dónde se normaliza (decisión abierta 2)

En Python, con las columnas normalizadas que ya guardan los modelos: no se depende de `unaccent`
(sólo PostgreSQL) y CI corre igual en SQLite. Para la aseguradora, que no tiene columna
normalizada y es un catálogo pequeño (decenas de filas), se normalizan sus nombres en memoria y se
filtra por sus ids; así no hace falta una migración ni queda una columna que desincronizar.

### D2 — Predicado de coincidencia (RN-2; decisión abierta 3)

Una póliza coincide si el texto normalizado está **contenido** en cualquiera de:

- el número de póliza (`numero_normalizado`);
- el nombre del tomador o del asegurado (`nombre_normalizado`);
- el documento del tomador o del asegurado, comparando sólo letras y dígitos (`79.512.334`,
  `79512334` y `79 512 334` son lo mismo), cuando el texto tiene al menos un dígito;
- el nombre de la aseguradora.

"Contiene" en todos los campos: es lo que espera la persona ("994-0024" encuentra
"994-0024-14"). Con volumen real, el número y el documento admiten un índice de trigramas en
PostgreSQL; se deja anotado para cuando exista el despliegue.

### D3 — Retardo y mínimo de caracteres (RN-1)

`useBusquedaAplicada(texto)` devuelve el texto que se aplica: el escrito, tras 300 ms sin cambios,
si tiene 2 caracteres o más (sin contar espacios de los extremos); si no, vacío. El listado
consulta con ese valor, de modo que escribir no dispara una consulta por tecla. Borrar el campo
se aplica igual tras el retardo.

### D4 — Intersección y conteo (CA-5, RN-3)

La búsqueda es un filtro más: `q` se combina con chip, aseguradora y ramo (HU-012 D5). Los
contadores de los chips y el total del encabezado se calculan con la búsqueda aplicada. El texto
vive en `SearchContext`, fuera del listado: cambiar de vista tabla/tarjetas, de página o abrir el
detalle y volver no lo borra.

### D5 — Estado vacío (CA-3)

Si hay búsqueda aplicada y no hay resultados, el listado muestra
`Ninguna póliza coincide con "<texto>"` y la acción "Limpiar búsqueda" (vacía el campo de la barra
superior); si además hay filtros activos, ofrece también "Limpiar filtros".

### D6 — Barra superior

El campo lleva `aria-label="Buscar póliza, cliente o documento"` y `data-testid="busqueda-global"`.
Enter desde otra pantalla abre `/polizas` con el texto ya escrito (el alcance de la HU es el
listado de pólizas).

## Risks / Trade-offs

- [Aseguradoras en memoria] Si el catálogo creciera a miles de filas convendría una columna
  normalizada; hoy son una decena.
- [Documento con dígitos de un número de póliza] Buscar "994-0024" también compara los dígitos
  con los documentos; una coincidencia accidental devolvería pólizas de ese cliente. Es el
  comportamiento esperado de "contiene" en documento.
