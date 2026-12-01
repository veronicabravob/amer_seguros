# HU-047 — Filtros múltiples, con búsqueda y exclusión, iguales en toda la aplicación

|  |  |
|---|---|
| **Épica** | E11 — Ajustes pedidos por AMER (30-nov) |
| **Prioridad** | Must |
| **Depende de** | HU-008 (clientes), HU-012 (pólizas), HU-019 (usuarios), HU-025 (exportar), HU-033 a HU-036 (cobros), HU-038 (tablero) |
| **Tipo** | Componente común + convención del API + ajuste de todas las pantallas con filtros |

## Historia

**Como** persona de la agencia
**quiero** elegir uno o varios valores en cualquier filtro, buscar dentro de él, excluir y
combinarlos igual en todas las pantallas
**para** ver exactamente la parte de la cartera que necesito sin repetir consultas.

## Pedido de la clienta

> «Los filtros en los tableros, en toda parte tiene que poder seleccionar uno o varios, además
> deben poder buscar, o sea ofrecer la mejor experiencia de usuario en toda la aplicación combinado
> con buen rendimiento en la consulta, pero sí debe poder usar varios ramos, categorías, etc. y
> combinar… o excluir, por ejemplo tener un seleccionar todo». «Todos los filtros de toda la
> aplicación deben funcionar igual».

## Inventario de filtros (antes → después)

| Pantalla | Filtro | Endpoint | Parámetro antes | HU-047 |
|---|---|---|---|---|
| Inicio (tablero) | — (no tenía) | `GET /api/dashboard/resumen` | — | `aseguradora`, `ramo`, `vendedor` (+ `_excluir`); opciones en `GET /api/dashboard/opciones` (caché) |
| Pólizas | Chips de estado | `GET /api/polizas`, `/api/polizas/resumen` | `estado` (uno) | `estado` varios (chips) |
| Pólizas | Aseguradora | ídem | `aseguradora` (uno) | varios + `aseguradora_excluir` |
| Pólizas | Ramo | ídem | `ramo` (uno) | varios + `ramo_excluir` |
| Pólizas | Documentos pendientes (HU-032) | ídem | `documentos=pendientes` | sin cambio (es sí/no) |
| Pólizas | Búsqueda global | ídem | `q` | sin cambio |
| Pólizas › Exportar (HU-025) | Los del listado | `POST /api/exportar/polizas` | `filtros.{estado,aseguradora,ramo,documentos,q}` | listas + `_excluir`, iguales al listado |
| Clientes | Chips de estado | `GET /api/clientes` | `estado` (uno; el chip venía de la URL) | `estado` varios |
| Clientes | Tipo | ídem | `tipo` (uno) | varios + `tipo_excluir` |
| Clientes | Ciudad | ídem | `ciudad` (uno, texto) | varias + `ciudad_excluir` (texto: sólo clave repetida) |
| Clientes | Búsqueda | ídem | `q` (no estaba en la URL) | sin cambio en el API; ahora en la URL |
| Clientes › Exportar (HU-025) | Los del listado | `POST /api/exportar/clientes` | `filtros.{estado,tipo,ciudad,q}` | listas + `_excluir` |
| Cobros › Por cobrar | Chips de estado | `GET /api/cobros/por-cobrar` | `estado` (uno) | `estado` varios |
| Cobros › Por cobrar | Aseguradora / vendedor | ídem | `aseguradora`, `vendedor` (uno) | varios + `_excluir` |
| Cobros › Por cobrar | Vencimiento desde / hasta, búsqueda | ídem | `desde`, `hasta`, `q` | sin cambio |
| Cobros › Recibos y caja | Chips de estado | `GET /api/cobros/recibos` | `estado` (uno) | `estado` varios |
| Cobros › Recibos y caja | Sede | ídem | `sede` (uno) | varias + `sede_excluir` |
| Cobros › Recibos y caja | Emitidos desde / hasta, búsqueda | ídem | `desde`, `hasta`, `q` | sin cambio |
| Cobros › Recibos y caja | Sede de la caja (cuadre) | `GET /api/cobros/caja`, `/cuadres` | `sede` | sin cambio: elige qué caja se cuadra, no filtra |
| Cobros › Por pagar | Historial de giros por aseguradora | `GET /api/cobros/giros` | `aseguradora` (uno; no estaba en la URL) | varias + `aseguradora_excluir`; en la URL |
| Cobros › Por pagar | Saldos por aseguradora | `GET /api/cobros/por-pagar` | — | sin filtros |
| Cobros › Comisiones | Pagos recibidos por aseguradora | `GET /api/cobros/pagos-comision` | `aseguradora` (uno; no estaba en la URL) | varias + `aseguradora_excluir`; en la URL |
| Cobros › Comisiones | Detalle de una aseguradora | `GET /api/cobros/comisiones-por-cobrar/{id}` | `saldadas` | sin cambio (casilla sí/no) |
| Configuración › Usuarios | Perfil | `GET /api/usuarios` | `rol` (uno) | varios + `rol_excluir` (y `estado` varios en el API); búsqueda y perfil en la URL |
| Configuración › Comisiones por vendedor (HU-018) | Vendedor, desde / hasta | `GET /api/comisiones` | `vendedor`, `desde`, `hasta` | sin cambio: el vendedor es el sujeto del informe (ver dudas) |
| Configuración › Aseguradoras, Ramos, Vendedores | Pestañas Activas / Inactivas, búsqueda | `GET /api/aseguradoras`, `/ramos`, `/vendedores` | `activa`/`activo`, `q` | sin cambio: son pestañas |
| Configuración › Sedes, catálogos simples | Búsqueda | `GET /api/sedes`, `/api/parametros/*` | `q` | sin cambio |
| Ficha de póliza (anexos, archivos, cobros, siniestros, historial) | — | — | — | sin filtros |
| Notificaciones (historial) | Cliente / póliza de la ficha | `GET /api/notificaciones` | `cliente`, `poliza` | sin cambio: los fija la ficha, no la persona |

## Criterios de aceptación

### CA-1 — Un solo filtro de selección múltiple
**CUANDO** una pantalla filtra por un catálogo (aseguradora, ramo, vendedor, sede, tipo, ciudad, perfil)
**ENTONCES** usa `FiltroMultiple`: botón con el resumen («Todos los ramos», «Autos», «3 ramos»,
«Todos menos Autos», «Todos menos 2») y panel con búsqueda sin tildes ni mayúsculas, casillas,
«Seleccionar todo» / «Ninguno» sobre lo buscado, Incluir / Excluir, «Limpiar» y «Aplicar».

### CA-2 — Se aplica al cerrar
**CUANDO** se marcan varias opciones
**ENTONCES** la consulta sale una sola vez al cerrar el panel («Aplicar», Esc o clic fuera).

### CA-3 — Teclado y accesibilidad
**CUANDO** se usa sólo el teclado
**ENTONCES** flecha abajo abre, flechas / Inicio / Fin recorren, Espacio o Enter marcan, Esc cierra
y devuelve el foco al botón, y Tab no sale del panel; la lista es `listbox` multiselección.

### CA-4 — Chips de varios a la vez
**CUANDO** se tocan varios chips de estado
**ENTONCES** quedan encendidos todos, «Todos» los apaga y, sin ninguno, vuelve «Todos». El total no
cuenta dos veces una fila que cumple dos chips.

### CA-5 — Limpiar filtros
**CUANDO** hay filtros activos
**ENTONCES** la barra dice cuántos («2 filtros activos») y «Limpiar filtros» los quita todos.

### CA-6 — Filtros en la URL
**CUANDO** se recarga o se comparte la página
**ENTONCES** los filtros siguen iguales: `?ramo=1&ramo=2`, `?ramo_excluir=3`,
`?estado=vigente&estado=vencida`, igual en todas las pantallas.

### CA-7 — Convención del API
**CUANDO** un listado, el tablero o una exportación reciben filtros
**ENTONCES** aceptan la clave repetida o con comas (no en texto libre), `_excluir`, y un solo valor
como antes; ids no positivos, valores desconocidos o más de 100 valores → 422.

### CA-8 — Exportar lo filtrado
**CUANDO** se exporta un listado con filtros múltiples
**ENTONCES** el archivo trae exactamente las filas del listado.

### CA-9 — Tablero filtrable
**CUANDO** se elige una aseguradora, un ramo o (con alcance de agencia) un vendedor en el tablero
**ENTONCES** todos los bloques se calculan sobre esa parte de la cartera, sin ampliar lo que el perfil ve.

## Decisiones

- **Convención de parámetros**: clave repetida (canónica; la arma `armarQuery` con un arreglo) o
  separada por comas, y sufijo `_excluir`. Helper único: `api/apps/core/filtros.py` (`Ids`,
  `Valores(...)`, `Textos`, `aplicar`, `filtrar_por_condiciones`, `total_de`, `MAX_VALORES = 100`).
  Los servicios aceptan también un valor suelto, así nada de lo que ya los llamaba cambia.
- **Patrón de chips**: «Todos» + chips que se suman o se quitan; sin ninguno vuelve «Todos». El
  primer clic deja un solo chip, como antes. Sin exclusión en los chips: «todos menos uno» es
  encender los demás.
- **Aplicar al cerrar** (no en cada casilla): rendimiento y menos parpadeo; Esc y clic fuera también
  aplican («lo que marcas es lo que queda»). «Limpiar» del panel aplica «Todos» y cierra.
- **Incluir todas las opciones = «Todos»** (no restringe ni ensucia la URL), salvo cuando hay una
  sola opción: elegirla es explícito.
- **Rendimiento**: `IN` / `NOT IN` sobre llaves foráneas (indexadas) o columnas con índice
  (`estado`, `ciudad_normalizada`); el plan de SQLite usa el índice de `ramo_id` (prueba). Las
  pruebas fijan que varios valores no agregan consultas; con varios chips se agrega sólo el conteo
  del total. Sin migraciones. `Cliente.tipo` no tiene índice: 3 valores, poca selectividad y pocos
  cientos de clientes; no vale la pena.
- **Caché de opciones**: `app/src/api/cache.ts` (5 minutos, se vacía al cerrar sesión) para las
  opciones del tablero. Los listados ya traen sus opciones en la misma respuesta (sin pedido extra).
- **Permisos**: los filtros se aplican después del alcance de cada perfil (`polizas_visibles`,
  cartera propia del tablero): nunca lo amplían. El filtro de vendedor del tablero no aparece con
  cartera propia.
- `useSeleccionEnUrl` para los listados sencillos (giros, pagos de comisión).

## Dudas para AMER

1. «Comisiones por vendedor» (HU-018) muestra un vendedor a la vez porque liquida a ese vendedor.
   ¿Quieren ver varios vendedores juntos (con una columna de vendedor y el total general)? Se dejó
   igual para no chocar con HU-037 (liquidación configurable).
2. En el tablero se filtra por ramo (subramo). ¿Prefieren filtrar por línea (ramo principal) como
   agrupa la composición? Ambos caben en el mismo componente.
3. Los enlaces de «Para hoy» del tablero abren el listado sin los filtros del tablero. ¿Los
   pasamos (aseguradora y ramo existen en pólizas; vendedor no)?
4. Los chips no tienen modo Excluir: «todos menos» se logra encendiendo los demás. ¿Suficiente?

## Notas de diseño

- Componente: `app/src/components/filtros/` (`FiltroMultiple.tsx`, `seleccion.ts`,
  `LimpiarFiltros.tsx`, `useSeleccionEnUrl.ts`); `Chips` admite `active` como lista. Clases nuevas
  `fm-*` y `.filtros-activos` en `global.css`, con `.sel`, `.seg`, `.ck` y `.btn` existentes; en
  móvil el panel es una hoja inferior.
- Cambio de OpenSpec: `openspec/changes/archive/2026-11-30-hu-047-filtros-multiples` (capacidad
  nueva `openspec/specs/filtros-multiples`).
- Pruebas: `apps/core/tests/test_filtros.py`, `apps/*/tests/test_filtros*.py` y los listados;
  vitest de `components/filtros`, páginas y `api/*`; e2e `hu-047-filtros-multiples.spec.ts` y las
  specs de HU-008, 012, 019, 025, 033, 035 y 036 adaptadas (`e2e/apoyo/filtros.ts`).
