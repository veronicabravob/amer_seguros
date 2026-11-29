# Diseño — HU-038 Tablero renovado

## Context

Ver `proposal.md` (Why). Hoy el tablero son cuatro endpoints (`kpis`, `atencion`, `produccion`,
`cartera-ramo`) sobre `apps.tablero.services.cartera(usuario)`, que parte de
`polizas_visibles` y recorta a las pólizas del asesor cuando `dashboard.ver` tiene alcance
`propias`. Datos disponibles sin migraciones: la liquidación congelada en cada póliza
(`prima_total`, `valor_comision`), `fecha_expedicion`, `estado`, `renovable`, `es_renovacion`,
aseguradora, ramo principal y vendedor; y las cuotas de HU-033 (`Cuota.valor`,
`Cuota.valor_pagado`, `fecha_vencimiento`).

Restricciones: diseño AMER obligatorio (tokens de `global.css`, sin librerías de UI ni de
gráficos), React 19 sin dependencias nuevas, cálculo en SQL con agregados.

## Goals / Non-Goals

**Goals**

- Un tablero de una pantalla: a 1920×1080 todo se ve sin desplazarse; a 1366×768, con poco
  desplazamiento; a 390 px, en una columna sin barra horizontal.
- Información de negocio (cuánto se vendió, cuánto se gana, cuánto se debe, qué se renueva) en
  vez de una lista de pólizas.
- Ningún bloque crece con el tamaño de la cartera.

**Non-Goals**

- Filtros de periodo o de sede en el tablero (se ve siempre el corte de hoy).
- Metas o presupuesto por vendedor (no existe el dato; ver Open Questions).
- Recaudo del mes: hoy no hay pagos migrados ni recibos de caja (HU-034); se mostraría siempre 0.
- Reescribir el alcance del listado de pólizas o de Por cobrar para el asesor.

## Decisions

### D1 — Un solo endpoint `GET /api/dashboard/resumen`

Devuelve todos los bloques en una respuesta: `indicadores`, `produccion`, `renovaciones`,
`cartera` (o `null`), `composicion` y `para_hoy`. Se eliminan los cuatro endpoints anteriores.

- *Por qué*: el tablero se pinta de una vez (sin cuatro estados de carga), los bloques comparten
  la misma fecha de corte y el número de consultas es fijo (doce, todas agregadas: ninguna crece
  con las filas). Medido sobre la base migrada (1.085 pólizas, 1.899 cuotas): 12 consultas y
  unos 150 ms para la agencia completa.
- *Alternativa*: un endpoint por bloque, como antes. Aísla errores, pero multiplica peticiones,
  estados de carga y pruebas, y el tablero ya no tiene bloques lentos.

### D2 — Indicadores y su comparación

| Tarjeta | Regla | Compara con | Permiso |
|---|---|---|---|
| Pólizas vigentes | `Vigente` y `fecha_fin ≥ hoy` | cierre del mes anterior, reconstruido (la regla de HU-021 D2) | `dashboard.ver` |
| Primas emitidas del mes | Σ `prima_total` expedidas del día 1 a hoy, sin canceladas | mismo periodo del mes anterior | `dashboard.ver` |
| Comisiones del mes | Σ `valor_comision` de esas mismas | mismo periodo del mes anterior | `comisiones.ver` |
| Cartera por cobrar | Σ saldo de cuotas con saldo, pólizas no canceladas; vencido aparte | — | `cobros.ver` |
| Renovaciones en 30 días | `Vigente`, `renovable`, `hoy ≤ fecha_fin ≤ hoy+30`; prima; y vencidas sin renovar en los últimos 30 días | — | `dashboard.ver` |

- *Mismo periodo* y no mes completo: el 5 del mes, comparar con todo el mes anterior siempre
  daría una caída. Si el mes anterior es más corto, se corta en su último día.
- Las primas cuentan nuevas y renovaciones (ambas son producción de la agencia); las canceladas
  no, porque la fecha de cancelación no se guarda (HU-021 D2).
- La cartera y las renovaciones no llevan variación: el saldo pasado no se puede reconstruir sin
  pagos fechados en todas las bases migradas, y una ventana móvil de 30 días no tiene «mes
  anterior» natural.

### D3 — Producción de doce meses en un solo eje

Columnas por mes con primas (azul `--brand`) y, con `comisiones.ver`, comisiones (`--teal`) al lado,
**sobre el mismo eje en pesos**. Ambas son pesos, así que un eje basta (nunca doble eje). El mes en
curso se resalta con la etiqueta en negrita y la lectura de arriba; al pasar el cursor, tocar o
enfocar con teclado un mes, la lectura muestra ese mes (primas, comisiones y pólizas). Tres líneas
guía con valores redondos en millones.

- Doce meses y no seis: con la base migrada se ve la estacionalidad (abril y noviembre altos).
- *Alternativa*: línea. Con doce puntos y dos series de escala muy distinta las columnas comparan
  mejor mes a mes y no sugieren continuidad entre meses.

### D4 — Renovaciones: ventanas y resultado de 90 días

- Ventanas 0–30, 31–60 y 61–90 días (pólizas renovables `Vigente`), con número y prima; barras
  horizontales con la proporción frente a la ventana mayor.
- Resultado de los vencimientos de los últimos 90 días (fin entre hoy−90 y ayer, sin canceladas):
  `Renovada` → renovadas; `Vigente` y renovable → sin renovar; `Vigente` y no renovable → no
  renovables. Porcentaje renovado = renovadas / total, un decimal.
- Se dice «sin renovar», no «perdidas»: el sistema no sabe si el cliente renovó por fuera (ver
  riesgos).

### D5 — Cartera por edades

Tramos por días de mora de cada cuota con saldo: al día (`fecha_vencimiento ≥ hoy`), 1–30, 31–60
y más de 60. Una sola consulta con `Sum(filter=…)` sobre `Cuota`. Se dibuja como barra segmentada
de 28 px (parte de un todo) con leyenda de saldo y número de cuotas por tramo. Colores en orden de
severidad con tokens: `--grn`, `--amb`, mezcla `--amb`/`--red` (`color-mix`) y `--red`; el texto
nunca lleva el color, lo lleva el punto de la leyenda. Sólo con `cobros.ver`.

### D6 — Composición de la cartera vigente

Una tarjeta con selector (`.seg`) Aseguradora · Ramo · Vendedor (este último sólo con alcance
`agencia`). Cinco grupos de mayor prima y «Otros»; participación sobre el total con barra de una
sola tinta (`--brand`). Comisión por grupo sólo con `comisiones.ver`. Reemplaza «Cartera por
ramo» (HU-023) y cubre «top vendedores» sin una tarjeta más.

- Base: pólizas vigentes (la misma de la primera tarjeta), para que los totales cuadren entre sí.
- *Alternativa*: ranking de vendedores por primas emitidas del año. Se descartó para no mezclar
  dos bases en la misma tarjeta; queda como pregunta abierta.

### D7 — «Para hoy» sustituye la bandeja

Conteos con enlace al listado filtrado que ya existe (no se crean filtros nuevos):

| Conteo | Enlace | Quién |
|---|---|---|
| Vencidas sin renovar | `/polizas?estado=vencida` | todos |
| Vencen en 30 días | `/polizas?estado=por_vencer` | todos |
| Cuotas vencidas (con saldo) | `/cobros?estado=vencida` | `cobros.registrar` (HU-033 D7: el asesor ve su vencimiento, no la cartera) |
| Compromisos de cobro de hoy (máx. 3 + total) | `/polizas/{id}?tab=cobros` | `cobros.ver` |

Los compromisos no tienen listado filtrable, por eso se muestran hasta tres con su enlace. Se
reutiliza `cobros.con_cobro_pendiente(…, incluir_vencidas=False)`. Desaparecen `atencion`,
`ver_todo`, `renovaciones_en_curso` y las acciones por fila («Renovar», «Contactar»…): la acción se
hace desde el listado, que ya tiene la acción masiva y la renovación.

### D8 — Diseño y tamaño

- Estructura: `.pagehd` compacto → fila de cinco `.kpi` compactos (icono junto a la etiqueta) →
  rejilla de tres columnas: Producción (2 columnas) + Para hoy; Renovaciones + Cartera por edades
  + Composición. Con un bloque menos (sin `cobros.ver`) la rejilla se reacomoda sola.
- Alturas fijas por bloque (no crecen con los datos); a 1100 px dos columnas, a 720 px una.
- Gráficos en HTML/CSS con tokens (como el `.prodchart` del prototipo), sin librerías.
- Se elimina la tarjeta «Actividad reciente» (datos fijos del prototipo).
- El marco no era usable a 390 px (barra lateral fija de 230 px). Desde 720 px la barra lateral
  pasa a una columna de iconos de 60 px (los textos siguen en el árbol accesible), la barra
  superior oculta el selector de agencia y el contenido usa 16 px de margen. Sólo CSS, en una
  media query: el escritorio no cambia.

### D9 — Rendimiento

Doce consultas fijas como máximo: indicadores (2: pólizas, con la reconstrucción al cierre
anterior y las primas/comisiones de los dos periodos, y cuotas), producción (1), renovaciones (1),
cartera por edades (1), composición (3, o 2 sin la vista por vendedor) y «Para hoy» (4: conteos,
cuotas vencidas, total de compromisos y los tres primeros con su saldo anotado, sin una consulta por
fila). Una prueba verifica que el número no cambia con más pólizas. Nada recorre filas en Python
salvo los 12 meses y los ≤ 6 grupos de la respuesta.

## Risks / Trade-offs

- [La base migrada no trae renovaciones enlazadas: el resultado de 90 días dirá 0 % renovado] →
  se rotula «sin renovar», no «perdidas»; se pide decisión al negocio (Open Questions).
- [Para el asesor, los enlaces de «Para hoy» abren listados de toda la agencia (decisión del
  2026-11-27: todos ven todas las pólizas)] → los conteos dicen «de tu cartera»; filtrar los
  listados por asesor queda como pregunta abierta.
- [Sin pagos registrados, toda cuota vencida suma a la mora] → es el dato real migrado; se
  corrige al registrar pagos (HU-033/HU-034).
- [Se rompe el contrato de `/dashboard/kpis` y compañía] → sólo los consume la SPA; las E2E se
  reescriben en el mismo cambio.

## Migration Plan

Sin migraciones. Despliegue normal; para volver atrás basta revertir la rama.

## Open Questions

- ¿Hay metas mensuales de producción por vendedor o por sede? Con ellas, la tarjeta de primas
  mostraría el avance contra la meta.
- ¿El ranking de vendedores debe ser por cartera vigente (hoy) o por primas emitidas del año?
- ¿Las pólizas vencidas sin renovar de la base migrada deben cerrarse (marcarse no renovables o
  renovadas) para que la tasa de renovación sea real?
- ¿El asesor debe ver los listados (Pólizas, Por cobrar) filtrados a su cartera, igual que el
  tablero?
