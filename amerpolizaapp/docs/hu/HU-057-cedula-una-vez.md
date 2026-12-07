# HU-057 — La cédula del cliente se pide una sola vez

|  |  |
|---|---|
| **Épica** | E12 — Ajustes pedidos por AMER (06-dic) |
| **Prioridad** | Must (error reportado en producción) |
| **Depende de** | HU-031 (archivos del cliente), HU-032 (documentos obligatorios), HU-016 (renovación) |
| **Tipo** | Corrección de una regla existente |

## Historia

**Como** usuaria que emite pólizas
**quiero** que la cédula de un cliente que ya la entregó con otra póliza no se me vuelva a pedir
**para** no cargar el mismo documento cada vez que el cliente compra una póliza nueva.

## Pedido textual (06-dic)

«el sistema sí está pidiendo obligatorio subir la cédula siempre. Creo que no está cogiendo que si
ya se subió la cédula una vez para el mismo cliente, o sigue pidiendo cuando se vuelve a montar otra
póliza del mismo cliente.»

## Contexto

Con HU-032 la cédula sólo contaba como entregada si estaba en la **ficha del cliente** (HU-031). La
cédula que se carga en el asistente quedaba guardada sólo en la póliza (así lo decía la spec), de
modo que la siguiente póliza del mismo cliente la volvía a pedir, y el indicador «Documentos
pendientes» la seguía mostrando en las pólizas del cliente que no la tenían.

## Criterios de aceptación

### CA-1 — Cédula ya entregada con otra póliza
**CUANDO** se emite (o renueva) una póliza de una línea que exige cédula para un tomador que ya
tiene una cédula no eliminada en su ficha **o** en cualquier póliza suya (como tomador)
**ENTONCES** el paso 4 muestra «Ya está en la ficha del cliente» o «Ya está en otra póliza del
cliente» en lugar de pedirla y el servidor no la exige.

### CA-2 — La cédula cargada queda en la ficha
**CUANDO** se carga la cédula con una póliza (asistente o pestaña Archivos) y la ficha del tomador
no tiene cédula
**ENTONCES** se guarda en la póliza y además una copia en la ficha del cliente, con su evento en la
actividad del cliente.

### CA-3 — Pendientes
**CUANDO** un cliente tiene su cédula en la ficha o en alguna de sus pólizas
**ENTONCES** ninguna de sus pólizas muestra la cédula en «Documentos pendientes» (detalle, marca del
listado y filtro). Una póliza sin la cédula de un cliente que no la ha entregado en ninguna parte
la sigue mostrando.

### CA-4 — Clientes existentes
**CUANDO** se ejecuta `manage.py copiar_cedulas_a_ficha` (simula por omisión; escribe con
`--aplicar`)
**ENTONCES** cada cliente sin cédula en la ficha que tiene una en sus pólizas recibe una copia de la
más reciente. No hace falta para que CA-1 y CA-3 funcionen (la regla es dinámica): sólo completa
las fichas.

## Reglas de negocio

- RN-1 — Cuenta sólo la cédula del **tomador** (las pólizas donde el cliente es tomador). Los
  archivos eliminados no cuentan.
- RN-2 — La copia en la ficha es un archivo independiente: eliminarla de la ficha no elimina la de
  la póliza ni al revés; mientras quede alguna, la cédula cuenta como entregada.
- RN-3 — Las demás exigencias (póliza, tarjeta de propiedad, contrato) no cambian: se piden con
  cada póliza (salvo la herencia de la renovación, HU-032).
- RN-4 — En la renovación la cédula de la ficha sigue teniendo prioridad (HU-032 D5): como la
  emisión ya la dejó en la ficha, la renovación no lleva otra copia de la cédula en su expediente.

## Datos y API

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/polizas/documentos-requeridos` | `origen` admite `otra_poliza` (la cédula está en otra póliza del tomador) |

Sin migraciones. Comando nuevo `copiar_cedulas_a_ficha` (simulación por omisión, `--aplicar`).

## Notas de diseño

Ver `openspec/changes/archive/2026-12-07-hu-057-cedula-una-vez/design.md`.

## Preguntas abiertas para AMER

1. ¿Otros documentos deben reutilizarse entre pólizas del mismo cliente, p. ej. la tarjeta de
   propiedad de la misma placa o el contrato? Hoy sólo la renovación los hereda.
2. ¿La cédula del **asegurado** (cuando es distinto del tomador) también debe pedirse?

## Hecho cuando

- [x] Unitarias y API: requeridos, verificación, pendientes (uno y por página), filtro del listado
  sin N+1, copia a la ficha y comando (`apps/polizas/tests/test_cedula_una_vez.py`).
- [x] Vitest: el paso 4 muestra «Ya está en otra póliza del cliente».
- [x] E2E `e2e/specs/hu-057-cedula-una-vez.spec.ts`.
