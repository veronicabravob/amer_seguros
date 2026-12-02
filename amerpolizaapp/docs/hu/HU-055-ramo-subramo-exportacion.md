# HU-055 — Ramo principal y subramo en columnas separadas en la exportación

|  |  |
|---|---|
| **Épica** | E12 — Ajustes pedidos por AMER (02-dic) |
| **Prioridad** | Should |
| **Depende de** | HU-005 (ramo principal y subramo), HU-025 (exportar), HU-042 (exportar por fechas) |
| **Tipo** | Ajuste de una exportación existente |

## Historia

**Como** administradora de la agencia
**quiero** que la exportación traiga el ramo principal y el subramo en columnas distintas
**para** armar tablas dinámicas por ramo y por subramo sin partir el texto en Excel.

## Pedido textual de AMER (02-dic)

«Base exportable – validar si se puede dejar los ramos principal y subramo separados para cuando se
genere informe en tablas dinámicas quede mejor; si se debe modificar en la creación de la póliza se
puede hacer, que se seleccione el ramo principal en una casilla y subramo en otra. Para que en el
Excel no salga como junto.»

## Contexto

Desde HU-042 la exportación de pólizas tiene «Ramo principal» y «Ramo», y «Ramo» repetía el
principal: «Autos/Vehículos · Livianos». El catálogo (HU-005) ya guarda por separado el ramo
principal y el subramo, así que no hace falta cambiar la creación de la póliza: la póliza apunta a
un ramo que ya sabe cuál es su principal y cuál su subramo.

## Criterios de aceptación

### CA-1 — Columnas separadas
**CUANDO** se exporta el listado de pólizas (Excel o CSV, con o sin rango)
**ENTONCES** la columna «Ramo» se llama ahora **«Subramo»** y trae sólo el subramo («Livianos»), y
«Ramo principal» sigue trayendo sólo el principal («Autos/Vehículos»).

### CA-2 — Ramos sin subramo distinto
**CUANDO** el subramo del catálogo repite el principal (p. ej. Salud · Salud)
**ENTONCES** «Subramo» trae ese mismo nombre («Salud»), nunca vacío, para que la tabla dinámica no
tenga un grupo «(en blanco)».

### CA-3 — Filas de anexos
**CUANDO** la exportación trae filas de anexos (HU-054)
**ENTONCES** llevan el mismo ramo principal y subramo de su póliza.

## Reglas de negocio

- RN-1 — Sólo cambia el archivo exportado. El listado y el detalle siguen mostrando
  «Principal · Subramo» en una sola columna (es lectura en pantalla, no tabla dinámica).
- RN-2 — El asistente de emisión no cambia: el selector de ramo ya elige un ramo del catálogo, que
  trae su principal y su subramo; separar la selección en dos casillas no era necesario para el
  pedido.
- RN-3 — Ninguna plantilla depende del título anterior «Ramo» (AMER lo confirmó en HU-042); las
  pruebas que lo leían se actualizaron.

## Exportaciones revisadas

| Exportación | Ramo | Cambio |
|---|---|---|
| Pólizas (`/api/exportaciones/polizas`, con o sin rango) | «Ramo principal» + «Ramo» | «Ramo principal» + «Subramo» |
| Clientes (`/api/exportaciones/clientes`) | no tiene | — |
| Cartera, Por cobrar, Por pagar, Comisiones | no se exportan a archivo | — |

## Preguntas abiertas para AMER

1. Para los ramos cuyo subramo repite el principal (Salud · Salud), ¿prefieren «Subramo» con el
   mismo nombre (lo implementado) o vacío?

## Hecho cuando

- [x] Unitarias en `apps/exportaciones/tests` (subramo, subramo igual al principal, filas de anexo).
- [x] E2E `e2e/specs/hu-042-exportar-por-fechas.spec.ts` con el encabezado nuevo.
