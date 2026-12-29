# HU-063 — Buscar pólizas por placa

|  |  |
|---|---|
| **Épica** | E13 — Cartera y seguimiento |
| **Prioridad** | Must (pedido de AMER, 29-dic) |
| **Depende de** | HU-003 (búsqueda global), HU-050 (riesgos de pólizas colectivas) |
| **Tipo** | Ampliación de HU-003 |

## Historia

**Como** usuaria de AMER
**quiero** encontrar una póliza escribiendo la placa del vehículo en el buscador
**para** no tener que buscar por el nombre del cliente o el número de póliza, que son más largos.

## Dónde está la placa

- **Pólizas individuales de autos:** en el campo «Riesgo» (en la base importada, unas 300 pólizas
  tienen ahí la placa, p. ej. `ABC123`; otras traen además marca o modelo).
- **Pólizas colectivas:** en cada vehículo de la pestaña Riesgos (HU-050).

## Criterios de aceptación

### CA-1 — Placa del riesgo
**CUANDO** se escribe una placa en el buscador superior, en Pólizas o en Por cobrar
**ENTONCES** aparecen las pólizas cuyo riesgo contiene esa placa, sin importar mayúsculas, espacios
ni guiones (`abc 123`, `ABC-123` y `abc123` encuentran `ABC123`). También sirve una parte de la
placa.

### CA-2 — Placa de un vehículo de una colectiva
**CUANDO** la placa es de un vehículo (activo o retirado) de una póliza colectiva
**ENTONCES** aparece esa póliza una sola vez, aunque varios vehículos coincidan.

### CA-3 — Lo demás sigue igual
La búsqueda por número, cliente, asegurado, documento y aseguradora no cambia. El texto del
buscador dice «Buscar póliza, cliente, documento, placa…».

### CA-4 — Búsquedas muy cortas
Con menos de 3 letras o dígitos no se busca por placa (traería casi todas las pólizas).

## Datos

- `Poliza.riesgo_normalizado`: el riesgo en minúsculas, sin acentos y sólo con letras y dígitos; se
  llena al guardar la póliza. La migración `0024_hu063_riesgo_normalizado` lo llena en las pólizas
  existentes.
- Sin cambios en la API: `GET /api/polizas?q=…` y `GET /api/cobros/por-cobrar?q=…`.

## Fuera de alcance

El campo propio de placa en las pólizas individuales de autos va con la fecha del SOAT (HU-062).
