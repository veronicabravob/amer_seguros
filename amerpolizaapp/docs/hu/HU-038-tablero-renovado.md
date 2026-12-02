# HU-038 — Tablero renovado

|  |  |
|---|---|
| **Épica** | E7 — Tablero y alertas |
| **Prioridad** | Must (pedido del cliente) |
| **Depende de** | HU-020, HU-021, HU-022, HU-023, HU-029, HU-033 |
| **Reemplaza** | La bandeja de HU-022 y los bloques de HU-021 y HU-023 |

## Historia

**Como** gerente, asesor o persona de Cobros de la agencia
**quiero** que el tablero me muestre en una sola pantalla cuánto se vendió y se ganó este mes,
cuánto se debe y con qué atraso, qué se renueva pronto y qué tengo que hacer hoy
**para** decidir sin recorrer listas largas de pólizas.

## Contexto

Comentario del cliente (2026-11-28): «el dashboard no me gusta tanto, porque tiene una lista que lo
alarga y no muestra información interesante a ellos, renuévalo para mejorar la información que se
muestra». El tablero anterior apilaba hasta diez pólizas en «Requiere tu atención», mostraba
indicadores de inventario (pólizas activas, prima en cartera) y una tarjeta «Actividad reciente»
con datos fijos del prototipo.

Pantalla: `/dashboard` (Inicio). Diseño en
`openspec/changes/archive/*-hu-038-tablero-renovado/design.md`.

## Qué se ve, por perfil

| Bloque | Administrador | Asesor comercial | Cobros | Técnico (HU-049) |
|---|---|---|---|---|
| Pólizas vigentes, primas del mes, por renovar en 30 días | agencia | su cartera | agencia | agencia |
| Comisiones del mes | sí | — | — | — |
| Cartera por cobrar y cartera por edades | sí | su cartera | sí | sí |
| Producción de 12 meses | primas y comisiones | primas | primas | primas |
| Renovaciones (30/60/90 días y resultado de 90 días) | sí | su cartera | sí | sí |
| Cartera vigente por aseguradora y ramo | sí | su cartera | sí | sí |
| Cartera vigente por vendedor | sí | — | sí | sí |
| Para hoy: vencidas y por vencer | sí | su cartera | sí | sí |
| Para hoy: cuotas vencidas | sí | — | sí | sí |
| Para hoy: compromisos de cobro (máx. 3) | sí | su cartera | sí | sí |

## Criterios de aceptación

### CA-1 — Indicadores
**CUANDO** el usuario abre el tablero
**ENTONCES** ve pólizas vigentes (con su variación frente al cierre del mes anterior), primas y
comisiones del mes (con su variación frente al mismo periodo del mes anterior), cartera por cobrar
con lo vencido resaltado y pólizas por renovar en 30 días con su prima; en millones, con el valor
exacto al pasar el cursor.

### CA-2 — Producción
**CUANDO** el usuario mira la producción
**ENTONCES** ve las primas (y, si ve comisiones, las comisiones) de cada uno de los últimos doce
meses sobre un mismo eje, el mes en curso resaltado y, al señalar un mes, sus primas, comisiones y
pólizas.

### CA-3 — Renovaciones
**CUANDO** hay pólizas renovables que vencen en los próximos 90 días o vencimientos en los últimos 90
**ENTONCES** el tablero muestra cuántas y cuánta prima vence a 0–30, 31–60 y 61–90 días, y de lo
vencido cuántas se renovaron, cuántas siguen sin renovar y cuántas no se renuevan, con el % renovado.

### CA-4 — Cartera por edades
**CUANDO** quien ve cobros abre el tablero
**ENTONCES** ve el saldo por cobrar repartido en al día, 1–30, 31–60 y más de 60 días de mora, con
cuotas y saldo por tramo, y un enlace a Por cobrar.

### CA-5 — Composición
**CUANDO** el usuario elige Aseguradora, Ramo o Vendedor
**ENTONCES** ve los cinco grupos de mayor prima vigente y «Otros», con su participación.

### CA-6 — Para hoy
**CUANDO** hay pendientes
**ENTONCES** «Para hoy» muestra conteos (vencidas sin renovar, por vencer en 30 días, cuotas
vencidas) que llevan al listado filtrado, y hasta tres compromisos de cobro del día con el total;
sin pendientes, «No tienes pendientes por ahora».

### CA-7 — Una pantalla
**CUANDO** el tablero se abre a 1920×1080, 1366×768 o 390×844
**ENTONCES** no hay barra horizontal; a 1920×1080 todo se ve sin desplazarse y a 1366×768 el
desplazamiento es menor que media pantalla.

### CA-8 — Base nueva
**CUANDO** la cartera está vacía
**ENTONCES** los indicadores están en cero sin variación y cada bloque dice qué falta.

## Reglas de negocio

- RN-1 — Vigente: `estado = Vigente` y fin hoy o después. Primas y comisiones del mes: pólizas
  expedidas del día 1 a hoy, nuevas y renovaciones, sin canceladas.
- RN-2 — La variación se omite cuando el valor de comparación es cero.
- RN-3 — Cartera: cuotas con saldo de pólizas no canceladas (HU-033 RN-4); días de mora desde el
  vencimiento de cada cuota.
- RN-4 — Resultado de renovaciones: vencimientos de los últimos 90 días sin canceladas; «sin
  renovar» son las que siguen vigentes y renovables (el sistema no sabe si se renovaron por fuera).
- RN-5 — Alcance: la cartera del usuario (`dashboard.ver`, HU-020); comisiones sólo con
  `comisiones.ver`; cartera con `cobros.ver`; cuotas vencidas en «Para hoy» con `cobros.registrar`;
  por vendedor sólo con alcance de agencia.
- RN-6 — Ningún bloque crece con el número de pólizas; el cálculo son consultas agregadas en número
  fijo.

## Datos y API (Django Ninja)

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/dashboard/resumen` | `indicadores`, `produccion` (12 meses), `renovaciones`, `cartera` (o `null`), `composicion`, `para_hoy` |

Se eliminan `/api/dashboard/kpis`, `/atencion`, `/produccion` y `/cartera-ramo`.

## Pendiente de decisión del negocio

- Metas mensuales de producción por vendedor o sede (para mostrar avance contra la meta).
- Ranking de vendedores por cartera vigente (hoy) o por primas emitidas del año.
- Cierre de las pólizas migradas vencidas sin renovar, para que el % renovado sea real.
- Si el asesor debe ver los listados de Pólizas y Por cobrar filtrados a su cartera.

## Hecho cuando

- [x] Unitarias: reglas de cada bloque, permisos, alcance del asesor, base vacía y número fijo de
  consultas (`api/apps/tablero/tests/`); Vitest de la página y del módulo del API.
- [x] E2E `e2e/specs/hu-038-tablero-renovado.spec.ts`: un `test()` por escenario de la spec.
