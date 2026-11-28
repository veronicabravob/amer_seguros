## Context

- Los listados de pólizas (HU-012) y clientes (HU-008) filtran y paginan en el servidor; HU-024 dejó
  la selección por página y la barra de acciones (`BarraAcciones`).
- La comisión ya no sale del backend sin `comisiones.ver` (HU-020 RN-2, `CAMPOS_DE_COMISION`).
- No hay cola de tareas en el proyecto (ni Celery ni similar).

## Goals / Non-Goals

**Goals**
- El archivo trae exactamente lo filtrado o lo seleccionado, con las columnas del listado.
- Las columnas sensibles se deciden en el backend, nunca en el frontend.

**Non-Goals**
- Segundo plano, plantillas, columnas a la carta, PDF, exportaciones programadas.
- Exportar comisiones o vendedores (HU-018, E6).

## Decisions

### D1 — Módulos (decisión abierta 3)

Pólizas y clientes, los dos listados que existen. Comisiones queda fuera hasta que E6 tenga su
listado.

### D2 — Contrato

`POST /api/exportar/polizas` (`polizas.ver`) y `POST /api/exportar/clientes` (`clientes.ver`):

```json
{"formato": "xlsx", "ids": [12, 15], "filtros": {"q": "sura", "estado": "por_vencer"}}
```

- `ids` no vacío → sólo esos registros, entre los que el usuario puede consultar, en el orden del
  listado (CA-2). Los filtros se ignoran.
- Sin `ids` → los registros del filtro (CA-1): pólizas `q`, `estado`, `aseguradora`, `ramo`;
  clientes `q`, `estado`, `tipo`, `ciudad`. Mismo filtro y orden que el listado
  (`polizas_filtradas`, `clientes_filtrados`), todas las páginas.
- Respuesta 200 con el archivo adjunto: `Content-Disposition: attachment;
  filename="polizas-2026-11-27.xlsx"` (CA-3, fecha de hoy en Colombia) y
  `X-Total-Registros`. Tipos: `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`
  y `text/csv; charset=utf-8`.
- Formato desconocido → 422.

### D3 — Exportación vacía (CA-5)

Sin registros → 409 `exportacion_vacia` ("No hay registros para exportar") y no se genera archivo.
La interfaz además no llama al API cuando el listado ya dice que hay 0 registros.

### D4 — Columnas por rol (CA-1, CA-4)

Las del listado en pantalla, en el mismo orden:

- Pólizas: Nº de póliza, Riesgo, Cliente, Documento, Aseguradora, Ramo, Prima anual (IVA incluido),
  Inicio de vigencia, Fin de vigencia, Estado, Días. Con `comisiones.ver` se agregan "% comisión"
  y "Comisión" (valores guardados de la póliza, HU-015 RN-3).
- Clientes: Cliente, Tipo, Tipo de documento, Documento, Teléfono, Correo, Ciudad, Pólizas, Estado.

`columnas(modulo, usuario)` decide la lista con `puede(usuario, "comisiones.ver")`: el valor de una
columna que el rol no tiene ni se calcula.

### D5 — Formatos (RN-1)

- XLSX (openpyxl): una hoja con el nombre del módulo, encabezado en negrita y fijo, dinero como
  número con formato `#,##0`, fechas como fecha (`dd/mm/yyyy`), anchos según el contenido.
- CSV: UTF-8 con BOM (para que Excel lo abra con tildes), separador coma, fin de línea CRLF,
  decimales con punto y fechas ISO.
- Inyección de fórmulas: todo texto que empiece por `=`, `+`, `-`, `@`, tabulador o retorno se
  prefija con `'` en ambos formatos (un nombre `=HYPERLINK(...)` no se ejecuta al abrir el archivo).

### D6 — Más de 5 000 filas (RN-2, decisiones abiertas 1 y 2)

No se introduce una cola de tareas en esta versión. La exportación es síncrona hasta 5 000 registros
(`EXPORTAR_LIMITE_SINCRONO`); por encima responde 409 `exportacion_grande` pidiendo acotar los
filtros. Punto de extensión: `services.exportar` es el único lugar donde se decidiría encolar la
generación y notificar al terminar (con el mismo comando programado de HU-026 o una cola), cuando
el producto defina el canal de entrega.

### D7 — Auditoría (RN-3)

Nueva acción de bitácora `exportar` (migración `core.0004`). Un evento por exportación con
`entidad = "exportacion"`, `entidad_id = <modulo>` y en `datos`: módulo, formato, filtros, ids (si
hubo selección), número de registros, columnas y nombre del archivo.

### D8 — Interfaz

- "Exportar" (`btn-exportar`) en la barra de herramientas de cada listado: exporta lo filtrado.
- "Exportar" (`bulk-accion-exportar`) en la barra de acciones masivas: exporta lo seleccionado.
- Ambos abren un `Modal` (`exportar-dialogo`) con "Se exportarán N pólizas del filtro actual" o
  "Se exportarán las 3 pólizas seleccionadas", el formato (`exportar-formato-xlsx`,
  `exportar-formato-csv`) y "Descargar" (`btn-descargar`). Exportar no modifica registros: este
  diálogo cumple la confirmación de CA-4 de HU-024.
- Con 0 registros el diálogo muestra el aviso `exportar-aviso` y no ofrece descargar; un 409 del API
  se muestra en el mismo aviso.
- La descarga usa `descargar()` del cliente del API (blob + enlace temporal con el nombre que manda
  el backend).
