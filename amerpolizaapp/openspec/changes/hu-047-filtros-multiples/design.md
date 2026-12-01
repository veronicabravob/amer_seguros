# Diseño — HU-047 filtros múltiples

## D1 — Convención única de parámetros

- Varios valores: **la clave repetida** (`?ramo=1&ramo=2`), que es lo que ya arma `armarQuery`
  del frontend con un arreglo y lo que Ninja recibe como lista. También se acepta `?ramo=1,2`
  en ids y valores fijos (cómodo para escribir a mano); en texto libre (ciudad) no, porque la
  coma puede ser parte del valor («Bogotá, D.C.»).
- Exclusión: **sufijo `_excluir`** (`?ramo_excluir=3`). Se prefirió a un `?ramo_modo=excluir`
  porque cada parámetro se entiende solo, se puede combinar (incluir y excluir a la vez se
  aplican los dos) y la validación es la misma. En la interfaz un filtro está en un solo modo.
- Un valor (`?ramo=5`) es una lista de uno: nada cambia para quien ya lo usaba.
- El mismo formato vive en la URL del navegador, así que un enlace del listado se puede pegar en
  otra pestaña o compartir.

## D2 — Helper del backend (`apps/core/filtros.py`)

Tipos de Pydantic anotados para los esquemas `Query[...]`: `Ids` (`list[PositiveInt]`),
`Valores(Literal/TextChoices)` y `Textos`; un `BeforeValidator` parte por comas y un
`AfterValidator` quita repetidos y corta en `MAX_VALORES = 100` (422 si se pasa: 100 ids caben de
sobra en cualquier catálogo de la agencia y evitan `IN` de miles). En los servicios, `aplicar`
(`__in` / `exclude`), `filtrar_por_condiciones` (OR de las condiciones de cada chip) y
`total_de` (con dos chips que se solapan —una póliza «Nueva» también es «Vigente»— el total se
cuenta con la consulta y no sumando conteos). Los servicios aceptan también un entero o un texto
(`como_lista`), así las llamadas y pruebas existentes no cambian.

Exclusión en llaves que admiten nulos (vendedor de la póliza): `exclude(vendedor_id__in=[x])`
conserva las pólizas sin vendedor, que es lo esperado de «Todos menos X».

## D3 — Rendimiento

Todos los filtros nuevos son `IN` sobre llaves foráneas (Django crea su índice) o sobre columnas
ya indexadas (`estado`, `fecha_fin`, `ciudad_normalizada` vía búsqueda); con `EXPLAIN` en SQLite
la consulta del listado de pólizas usa el índice de `ramo_id`/`aseguradora_id`. No hace falta
migración. Las pruebas fijan el número de consultas de los listados (`django_assert_num_queries`)
para que varios valores no agreguen consultas. En el frontend el panel aplica al cerrar: marcar
cinco opciones dispara una consulta, no cinco.

## D4 — Componente y patrón de chips

`FiltroMultiple` reutiliza `.sel` para el botón (mismo alto y radio que los selectores de hoy),
`.seg` para Incluir/Excluir, `.ck` para las casillas y `.btn` para las acciones; se agregan sólo
las clases `fm-*` de posición y lista. El panel es un diálogo con foco atrapado que contiene un
`listbox` multiselección con `aria-activedescendant` (las flechas no mueven el foco real, así la
búsqueda sigue a un Tab). En móvil (≤ 720 px) el panel es una hoja inferior con fondo.

Chips: se extiende `Chips` (no un componente nuevo): `active` puede ser lista, `todos` es la
clave del chip «Todos» y `alternarChip` implementa el patrón único (Todos limpia, los demás se
suman o se quitan, sin ninguno vuelve a Todos). Un primer clic sobre «Todos» encendido deja un
solo chip, igual que antes: los flujos de un estado no cambian.

## D5 — Estado en la URL

Cada pantalla lee y escribe sus filtros con `leerSeleccion` / `escribirSeleccion`
(`components/filtros/seleccion.ts`). Pólizas, Por cobrar y recibos ya guardaban filtros en la URL
(HU-012 D7, HU-033, HU-034); clientes, giros, pagos de comisiones, usuarios y el tablero pasan a
guardarlos también. Cambiar un filtro vuelve a la página 1.

## D6 — Tablero

`GET /api/dashboard/resumen` acepta `aseguradora`, `ramo`, `vendedor` (+ `_excluir`) y filtra
`cartera(usuario)`, de la que salen todos los bloques: nada nuevo que revisar por bloque y el
alcance del perfil (HU-020) se aplica antes. El filtro de vendedor sólo se ofrece con alcance de
agencia (con cartera propia todas las pólizas ya son del asesor). Las opciones salen de
`GET /api/dashboard/opciones` (aseguradoras, ramos y vendedores presentes en la cartera visible)
y el frontend las guarda en `api/cache.ts` cinco minutos, vaciándose al cerrar sesión.

## D7 — Fuera de alcance (decisiones)

- La sede de la caja en «Recibos y caja» y el vendedor de «Comisiones por vendedor» eligen el
  sujeto de la vista (se cuadra una caja; se liquida un vendedor): no son filtros de un listado.
- Las pestañas Activos / Inactivos de los catálogos son pestañas, no filtros.
- «Documentos pendientes» en pólizas es un sí/no: queda como está.
