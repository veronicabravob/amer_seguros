## Context

- HU-020 dejó en la matriz `cobros.ver` y `cobros.registrar` para Administrador y Cobros; el
  asesor comercial no tenía `cobros.ver`, pero HU-029 CA-4 pide que vea la bitácora en lectura.
- La póliza guarda `total_pagar` (HU-015) y un anexo (HU-027) puede cambiarlo.
- E7 (HU-022, rama `epica/E7-tablero`, aún no integrada con esta épica) dejó
  `apps.tablero.services.cobros_pendientes(polizas)` como punto de extensión que hoy devuelve
  `polizas.none()`.

## Goals / Non-Goals

**Goals:** bitácora de gestiones inmutable, estado de cobro y saldo derivados, registro de pagos
con tope, lectura para el asesor, y la consulta de cobros pendientes lista para la bandeja.

**Non-Goals:** conciliación bancaria, facturación, planes de cuotas, recordatorio automático al
cliente (HU-026), catálogo configurable de resultados.

## Decisions

### D1 — Modelos

`GestionCobro`: póliza, canal, resultado, observación, fecha comprometida (sólo con "Pago
comprometido"), próximo contacto, autor y fecha. `PagoCobro`: póliza, valor, fecha, referencia,
autor y fecha. Ambos heredan de `RegistroInmutable`: `save()` rechaza actualizaciones y `delete()`
se niega (RN-2). No hay endpoints de edición ni de borrado.

### D2 — Canales y resultados (RN-1, decisión abierta 2)

Canales fijos: Llamada, WhatsApp, Correo, Visita. Resultados fijos: No contesta, Volver a llamar,
Pago comprometido, Información enviada, Se niega a pagar. Pasar a catálogo (HU-006) es una
decisión del producto.

### D3 — Estado de cobro (CA-2, decisión abierta 1)

Derivado, nunca guardado, en este orden:
1. **Pagada**: saldo 0.
2. **Pago comprometido**: la última gestión es "Pago comprometido" y su fecha es hoy o futura
   (se muestra la fecha comprometida).
3. **En mora**: la última gestión es "Pago comprometido" y la fecha ya pasó sin saldar.
4. **Pendiente**: cualquier otro caso con saldo.

### D4 — Saldo (RN-3, decisión abierta 3)

`saldo = máx(0, total a pagar − suma de pagos)`. La póliza nace con saldo igual a su total a pagar
(sin cuotas). Un pago con valor ≤ 0, mayor que el saldo o con fecha futura → 422. Un anexo que
cambia el total cambia el saldo.

### D5 — Próximo contacto y bandeja (CA-5)

El próximo contacto es el de la **última** gestión; si es "Pago comprometido" y no se indicó, es la
fecha comprometida. Ni la fecha comprometida ni el próximo contacto pueden ser anteriores a hoy.
`cobros.con_cobro_pendiente(polizas, dia)` filtra las pólizas con saldo cuyo próximo contacto es
hoy o anterior; el detalle lo muestra como "Pendiente hoy". Al integrar E7, la bandeja usa esa
función en `apps.tablero.services.cobros_pendientes` (una línea); esta rama no toca `apps/tablero`
porque no existe aquí (E7 se integra aparte, y E8 trabaja sobre ella en paralelo).

### D6 — Permisos (CA-4, decisión abierta 4)

- `cobros.ver` se amplía al **Asesor comercial** (todas las pólizas, como el resto de la consulta):
  ve la bitácora en lectura. Recepción no la ve (la pestaña se oculta y el API responde 403).
- `cobros.registrar` (gestiones y pagos): Administrador y Cobros, sin cambios.

### D7 — API

| Método | Ruta | Permiso | Respuestas |
|---|---|---|---|
| GET | `/api/polizas/{id}/cobros` | `cobros.ver` | 200 estado, saldo, gestiones y pagos |
| POST | `/api/polizas/{id}/cobros` | `cobros.registrar` | 201, 403, 404, 422 |
| POST | `/api/polizas/{id}/pagos` | `cobros.registrar` | 201, 403, 404, 422 |

Cada gestión y cada pago dejan un evento en la actividad de la póliza (`tipo: cobro` / `pago`).
