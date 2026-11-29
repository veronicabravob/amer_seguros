## Context

- La póliza guarda `forma_pago` (Contado, Financiado, Fraccionado), `total_pagar`, la vigencia y
  la comisión congelada (HU-015, HU-018). No tiene periodicidad, cuotas ni vencimientos.
- HU-029 dejó `GestionCobro` y `PagoCobro` (inmutables, `RegistroInmutable`) en `apps.polizas`,
  el saldo global `total_pagar − pagos` y el estado derivado (Pagada, Pago comprometido, En mora,
  Pendiente) en `apps/polizas/cobros.py`; `con_cobro_pendiente` alimenta la bandeja (HU-022).
- Todo alta de póliza pasa por `services.registrar_alta` (emisión HU-014, renovación HU-016, las
  dos variantes multipart de HU-032 y la semilla); la importación guarda con `persistir`.
- El origen (SoftSeguros) trae `PERIODICIDAD DEL PAGO` (Anual 1046, Mensual 38, Trimestral 1) y
  `ESTADO CARTERA` ("Sin pagos Asignados" 1033, "Pendiente por pagar" 52), hoy sólo en
  `RegistroImportado.datos`. `VALOR FINANCIACION` siempre viene vacío.
- El pago es **mixto**: a veces el cliente paga a AMER (AMER emite recibo, entra al cuadre de caja
  y queda por girar a la aseguradora), a veces paga directo a la aseguradora (AMER sólo lo
  registra; no se le debe nada a la aseguradora por ese pago).

## Goals / Non-Goals

**Goals:** el modelo de datos de toda la épica Cobros (D12) y, de él, lo de HU-033: periodicidad,
cuotas, aplicación de pagos con quién recibió, cartera en la póliza, listado Por cobrar,
importación y completado de bases existentes, bandeja y avisos.

**Non-Goals (HU-033):** recibos y cuadre de caja (HU-034), giros a aseguradoras (HU-035),
comisiones por cobrar (HU-036), liquidación de vendedores por lo pagado (HU-037), intereses de
mora, devoluciones de prima por cancelación o por un anexo que baja el total, financiación con
terceros, KPI de cartera vencida en el tablero y acciones masivas en Por cobrar.

## Decisions

### D1 — Periodicidad en la póliza

`Poliza.periodicidad`: `Unica` ("Única (contado)"), `Anual`, `Semestral`, `Trimestral`,
`Bimestral`, `Mensual`. Los valores del origen se reconocen por su texto normalizado (Anual,
Semestral, Trimestral, Bimestral, Mensual, y Única / Contado / Pago único → `Unica`).

- Vacío (`""`) sólo existe en pólizas anteriores a HU-033 hasta que se materializan sus cuotas
  (D8); toda póliza nueva nace con un valor.
- **Periodicidad inicial** (`cuotas.periodicidad_inicial`): la del `RegistroImportado` de la
  póliza si existe y se reconoce; si no, por `forma_pago`: Contado → Única, Financiado y
  Fraccionado → Mensual (supuesto revisable con AMER; es sólo el punto de partida y se cambia
  desde la cartera).
- Emisión: el asistente la pide en el paso 3 (por omisión Única). Una periodicidad con más de una
  cuota deja `forma_pago = Fraccionado`; Única deja Contado. Renovación: hereda la de la póliza de
  origen salvo que se envíe otra.

### D2 — Número de cuotas y vencimientos

- Meses por periodo: Anual 12, Semestral 6, Trimestral 3, Bimestral 2, Mensual 1. Única → 1 cuota
  sin importar la vigencia.
- `N = máx(1, redondeo_mitad_arriba(meses_de_vigencia / meses_por_periodo))` con los meses de
  HU-016 (`renovacion.meses_de_vigencia`). Así una póliza de 11 o 13 meses "Anual" tiene 1 cuota
  y una de 24 meses tiene 2; Mensual de 12 meses → 12; Trimestral de 12 → 4.
- Vencimiento de la cuota k (1..N): `sumar_meses(inicio, (k−1)·meses_por_periodo) + 30 días`. El
  plazo de 30 días sigue el art. 1066 del Código de Comercio (la prima se paga a más tardar dentro
  del mes siguiente a la entrega de la póliza) y hace determinista la mora: una póliza que empezó
  hace 30 días tiene su primera cuota venciendo hoy, todavía no vencida.
- Alternativa descartada: vencer al inicio de cada periodo; dejaba en mora toda póliza el mismo
  día de su inicio.

### D3 — Valor de las cuotas

`repartir(total, N)`: cuota base = `total / N` redondeada al peso con `ROUND_HALF_UP`; las N−1
primeras llevan la base y la última el residuo, así la suma es exactamente el total (incluidos
los centavos del total, que van a la última). Si la base redondeada hace negativa la última
(totales de pocos pesos con muchas cuotas) se usa la base truncada; si el total es menor que N
pesos, una sola cuota. Total ≤ 0 → sin cuotas (la cartera lo dice: "Sin valor por cobrar").

### D4 — Modelo `Cuota` y estado derivado

`Cuota(ModeloAuditable)`: `poliza` (CASCADE, `related_name="cuotas"`), `numero` (1..N, único
por póliza), `fecha_vencimiento` (indexada), `valor`, `valor_pagado`.

- **`valor_pagado` se guarda** (desnormalizado = suma de sus `AplicacionPago`): el listado global
  filtra, cuenta y suma saldos en SQL sin subconsultas por fila. Sólo lo escriben `cuotas.py`
  dentro de la transacción del pago; una prueba verifica que coincide con las aplicaciones.
- **El estado no se guarda**: depende de hoy (como la vigencia de HU-012). Se deriva en Python
  (`cuotas.estado_de_cuota`) y en SQL (`cuotas.condicion_estado`), en este orden:
  1. **Pagada**: saldo 0.
  2. **Vencida**: saldo > 0 y vencimiento anterior a hoy (días de mora = hoy − vencimiento).
  3. **Parcial**: saldo > 0, con abonos y sin vencer.
  4. **Pendiente**: sin abonos y sin vencer.
- Una cuota de una póliza **Cancelada** no se cobra: no sale en Por cobrar, ni en la bandeja ni
  en los avisos (la anulación con prorrata es de una HU futura). Las de pólizas Renovadas o ya
  vencidas sí, porque la deuda sigue.

### D5 — Regeneración (`cuotas.sincronizar`)

Se llama al dar de alta (vía `registrar_alta`), al registrar un anexo que cambia el total
(HU-027), al cambiar la periodicidad, al resembrar y al reimportar. Reglas:

1. Se **conservan** las cuotas con abonos (`valor_pagado > 0`), pagadas o parciales, con su valor,
   su vencimiento y sus aplicaciones. Nunca se borra ni se rebaja lo pagado (la FK de
   `AplicacionPago` a la cuota es `RESTRICT`).
2. Se borran las cuotas sin abonos y el **pendiente** `total_pagar − Σ valor de las conservadas`
   se reparte (D3) en las fechas del plan ideal (D2) que no ocupa una conservada.
3. Si el pendiente es negativo (el total bajó por debajo de lo ya planeado), se rebajan las
   parciales hasta su valor pagado, de la última a la primera; si aun así sobra, las cuotas quedan
   en lo pagado y la diferencia se informa como **saldo a favor** del cliente (devolución: HU
   futura).
4. Si no queda ninguna fecha libre, el pendiente va en una cuota con el último vencimiento del
   plan (o el de la última conservada, si es posterior).
5. Las cuotas se renumeran por vencimiento (conservadas primero en empate). Si el resultado es
   idéntico al actual no se escribe nada (reimportar o resembrar no cambia ids).

### D6 — Pagos aplicados a cuotas

`PagoCobro` (sigue inmutable) gana `recibido_por` (`amer` "AMER", `aseguradora` "Aseguradora
directo", `sin_dato` "Sin dato") y `medio` (efectivo, transferencia, consignación, tarjeta, link
de pago de la aseguradora, otro; vacío en los anteriores). Nuevo `AplicacionPago(pago, cuota,
valor)`: qué parte de cada pago fue a cada cuota.

- **Aplicación**: a las cuotas con saldo de la más antigua a la más nueva (vencimiento, número).
  Opcionalmente `cuota_id`: se abona primero a esa cuota y el resto sigue el orden anterior. Así
  el caso común no pide nada y el caso "el cliente paga la cuota 3" es posible.
- **RN-3** se mantiene: el valor no puede exceder el saldo de la póliza (suma de saldos de sus
  cuotas). La API exige `recibido_por` ∈ {amer, aseguradora}; `sin_dato` es sólo de la migración.
  Por omisión (compatibilidad con HU-029): `amer` y `otro`; la interfaz preselecciona AMER y
  Transferencia.
- **Migración de los pagos existentes**: `recibido_por = sin_dato`, `medio = ""`. Decisión: no
  inventar quién recibió (en los datos reales casi no hay pagos de HU-029); con `amer` HU-035
  calcularía deudas fantasma con las aseguradoras. HU-034 y HU-035 sólo consideran `amer`. Sus
  aplicaciones a cuotas las hace `generar_cuotas` (o la materialización perezosa, D8) por fecha
  de pago, de las cuotas más antiguas a las más nuevas.
- El evento de actividad conserva el texto de HU-029 ("Registró un pago de $ X · saldo $ Y") y
  añade en `datos` quién recibió, el medio y las cuotas abonadas.

### D7 — Estado de cobro y bandeja (HU-029 ampliado)

- Saldo de la póliza = Σ saldos de sus cuotas (sin cuotas: `máx(0, total − pagos)`).
- Estado: Pagada → Pago comprometido (compromiso vigente) → **En mora** (compromiso incumplido
  **o** alguna cuota vencida) → Pendiente. Se exponen además `cuotas_vencidas` y
  `saldo_vencido`.
- `con_cobro_pendiente(polizas, dia, incluir_vencidas=True)`: pólizas con próximo contacto
  cumplido y saldo (HU-029 CA-5) **o** con cuotas vencidas. La bandeja incluye las de cuotas
  vencidas sólo a quien tiene `cobros.registrar` (Administrador y Cobros): es su trabajo; el
  asesor sigue recibiendo los recordatorios de sus gestiones y ve la mora en la cartera y en Por
  cobrar. Así su bandeja personal no se llena de cartera antigua. Orden de las filas de cobro: la
  fecha más antigua entre el próximo contacto y la primera cuota vencida. El detalle dice
  "N cuotas vencidas · saldo $ X".

### D8 — Materialización perezosa y comando `generar_cuotas`

La migración sólo cambia el esquema (y deja `sin_dato` en los pagos existentes). Las cuotas de
las pólizas existentes se crean con `manage.py generar_cuotas [--aplicar]` (simulación por
omisión, idempotente): fija la periodicidad vacía con `periodicidad_inicial` (origen importado o
forma de pago), genera las cuotas que faltan y aplica los pagos aún sin aplicar. Imprime cuántas
pólizas tomaron la periodicidad del origen o de la forma de pago, cuotas creadas, pagos aplicados
y pólizas sin valor por cobrar. Como red de seguridad, `cuotas.asegurar(poliza)` hace lo mismo
para una sola póliza al abrir su cartera o registrar un pago (escribe una sola vez). Por cobrar
sólo lista cuotas materializadas: tras `migrate` hay que correr el comando.

### D9 — Importación

- `PERIODICIDAD DEL PAGO` → `Poliza.periodicidad` (deja de ir a `RegistroImportado.datos`). Texto
  desconocido → la de la forma de pago, con aviso en el reporte.
- `ESTADO CARTERA` sigue en `datos` (procedencia) y **nunca crea pagos**: "Pendiente por pagar"
  y "Sin pagos Asignados" dejan todas las cuotas pendientes. "Sin pagos Asignados" significa que
  SoftSeguros no tenía pagos asignados a la póliza: no sabemos si se pagó a la aseguradora, y lo
  fiel es no afirmar un pago. Otro valor → aviso informativo "las cuotas quedan pendientes;
  registra los pagos en la cartera". Riesgo y mitigación en Risks.
- Tras persistir cada póliza, `cuotas.sincronizar` (idempotente por D5.5).

### D10 — Listado Por cobrar (`GET /api/cobros/por-cobrar`)

Nueva app `apps.cobros` (sin modelos en HU-033): las vistas de agencia de la épica viven aquí;
los datos por póliza (`Cuota`, `PagoCobro`, `AplicacionPago`) siguen en `apps.polizas`, junto a
HU-029, para no mover modelos con migraciones de estado.

- Cuotas con saldo de las pólizas visibles (`polizas_visibles`) no canceladas, ordenadas por
  vencimiento y número. Permiso `cobros.ver`.
- Filtros combinables: `q` (número de póliza, tomador o asegurado, documento, aseguradora: la
  búsqueda de HU-003), `estado` (vencida, parcial, pendiente), `aseguradora`, `vendedor`,
  `desde`/`hasta` (vencimiento). 25 por página, máx. 100.
- Respuesta: filas (cuota "n/N", póliza, cliente y documento, aseguradora, ramo, vencimiento,
  valor, pagado, saldo, estado, días de mora, vendedor), `conteos` por estado con los filtros salvo
  el estado, `totales` (saldo y saldo vencido del filtro), opciones de aseguradora y vendedor.
- SPA `/cobros`: `.pagehd` → pestañas (Por cobrar activa; Recibos y caja, Por pagar a
  aseguradoras y Comisiones por cobrar como marcadores sin acción, igual que "Anexos" en el
  listado de pólizas) → `.toolbar` (buscador, chips, `.selctl`) → tabla `.tbl` compacta sin
  desplazamiento horizontal desde 1280 px → `.pager`. Fila → `/polizas/{id}?tab=cobros`.

### D11 — Permisos y menú

Se reutilizan `cobros.ver` (sección y lectura) y `cobros.registrar` (pagos). `SECCIONES` gana
`cobros` después de `polizas` (grupo Operación): Administrador, Asesor comercial y Cobros la ven;
Recepción no. Cambiar la periodicidad exige `polizas.editar` sobre esa póliza (es un dato de la
póliza, como un anexo) y que no esté Cancelada. No hay acciones nuevas en la matriz.

### D12 — Modelo de datos de la épica Cobros (HU-033 a HU-037)

```
Poliza 1─* Cuota 1─* AplicacionPago *─1 PagoCobro *─0..1 ReciboCaja *─0..1 CuadreCaja   (HU-034)
                     │                    └ recibido_por: amer | aseguradora | sin_dato
                     └──────── 1─* DetalleGiro *─1 GiroAseguradora *─1 Aseguradora       (HU-035)
Poliza 1─* Cuota 1─* ComisionCausada 1─* AplicacionComision *─1 PagoComisionAseguradora (HU-036)
Vendedor 1─* LiquidacionVendedor 1─* DetalleLiquidacion (póliza o cuota)                (HU-037)
```

**HU-033 (esta):** `Poliza.periodicidad`, `Cuota`, `PagoCobro.recibido_por`/`medio`,
`AplicacionPago`.

**HU-034 Recibos y cuadre de caja** (agrega, no cambia lo anterior):
- `ReciboCaja`: consecutivo por sede (único), fecha, sede, cliente, valor, medio, estado
  (Emitido, Anulado + motivo), `cuadre` (FK nula). Un recibo agrupa uno o más `PagoCobro` del
  mismo cliente recibidos por AMER (`PagoCobro.recibo` FK nula, se agrega). Sólo los pagos con
  `recibido_por = amer` llevan recibo; los de la aseguradora directo, nunca.
- `CuadreCaja`: sede, usuario, fecha, totales por medio (calculados de sus recibos), efectivo
  contado, diferencia, estado (Abierto, Cerrado). Cerrar fija los recibos del día; un recibo
  anulado después del cierre se refleja en el cuadre siguiente.
- Anular un recibo no borra el pago (inmutable): se registra un pago de reverso (valor negativo
  aplicado a las mismas cuotas) o se agrega `PagoCobro.anulado_por` — decisión de HU-034.

**HU-035 Por pagar a aseguradoras:**
- Lo adeudado a cada aseguradora = Σ `AplicacionPago.valor` de pagos con `recibido_por = amer`
  menos lo ya girado. Los pagos directos a la aseguradora no generan deuda.
- `GiroAseguradora` (aseguradora, fecha, valor, referencia, medio, estado) y `DetalleGiro`
  (giro, `aplicacion` FK a `AplicacionPago`, valor): permite giros parciales y saber qué cuota
  quedó girada. Opción por aseguradora de girar neto de comisión (`Aseguradora.gira_neto`, se
  agrega) cuando AMER descuenta su comisión al girar.

**HU-036 Comisiones por cobrar:**
- La comisión se **causa** cuando la cuota se paga (por cualquiera de las dos vías):
  `comisión causada de la cuota = comision_neta × valor pagado de la cuota / total_pagar`
  (proporcional; redondeo al peso con residuo en el último abono). Se puede derivar sin tabla o
  materializar en `ComisionCausada(cuota, valor, fecha)` si se necesita congelarla.
- `PagoComisionAseguradora` (aseguradora, fecha, valor, referencia, retenciones) y
  `AplicacionComision` (pago de comisión, póliza o cuota, valor). Por cobrar = causada −
  aplicada. Si la aseguradora gira neto (HU-035), el giro mismo cuenta como comisión cobrada.

**HU-037 Liquidación de vendedores configurable:**
- Parámetro de agencia `liquidacion_vendedores`: `emision` (por omisión, comportamiento actual de
  HU-018: la comisión congelada se liquida por fecha de expedición) o `pagado` (sólo lo pagado).
- En `pagado`: comisión del vendedor del periodo = Σ sobre cuotas con pagos en el periodo de
  `vendedor_total_pagar × aplicado en el periodo / total_pagar`.
- `LiquidacionVendedor` (vendedor, desde, hasta, modo, total, estado) y `DetalleLiquidacion`
  (póliza, cuota nula, base, valor) para congelar lo liquidado y no pagar dos veces.

Todo cuelga de `Cuota` y `AplicacionPago`: las HU siguientes agregan modelos y pantallas sin
cambiar los de HU-033. Las páginas nuevas se montan como pestañas de `/cobros`.

## Risks / Trade-offs

- [1033 pólizas importadas "Sin pagos Asignados" quedarán con cuotas pendientes y muchas
  vencidas] → es lo que dice el origen; Por cobrar filtra por vencimiento y la bandeja sólo las
  muestra a Cobros/Administrador. Decisión de negocio pendiente con AMER: si confirma que ese
  histórico se pagó directo a la aseguradora, una HU corta agrega la acción masiva "Registrar pago
  directo a la aseguradora" sobre la selección de Por cobrar.
- [`valor_pagado` desnormalizado puede divergir] → sólo `cuotas.py` lo escribe, dentro de la
  transacción con la póliza bloqueada; prueba de consistencia.
- [La materialización perezosa escribe en un GET] → una sola vez por póliza y sólo si le faltan
  cuotas; el comando es el camino normal.
- [Periodicidad por forma de pago es un supuesto] → sólo aplica a pólizas sin dato de origen y se
  corrige desde la cartera; las cuotas sin abonos se regeneran.
- [El aviso de cobro por vencer queda apagado] → `NOTIFICACIONES_VENTANAS_COBRO_DIAS` vacío por
  omisión: AMER debe aprobar el texto y la ventana antes de escribir a clientes reales.

## Migration Plan

1. `migrate` (polizas 0012): agrega `Poliza.periodicidad` (vacío), `PagoCobro.recibido_por`
   (`sin_dato` en los existentes) y `medio`, y crea `Cuota` y `AplicacionPago`. Reversible: la
   reversa borra las tablas nuevas y las columnas.
2. `python manage.py generar_cuotas` (simulación, revisar el resumen) y luego `--aplicar`.
3. Reversa: `migrate polizas 0011` (se pierden cuotas y aplicaciones; los pagos siguen).
