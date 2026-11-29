# HU-033 — Cuotas y cartera de la póliza (base del módulo Cobros)

|  |  |
|---|---|
| **Épica** | E10 — Cobros |
| **Prioridad** | Must (pedido del cliente: migración desde SoftSeguros) |
| **Depende de** | HU-014, HU-015, HU-016, HU-020, HU-022, HU-026, HU-027, HU-029, HU-032 |
| **Habilita** | HU-034, HU-035, HU-036, HU-037 |

## Historia

**Como** persona de Cobros de la agencia
**quiero** que cada póliza tenga su plan de cuotas con vencimientos, que cada pago se aplique a
sus cuotas diciendo quién lo recibió, y ver en un solo listado todo lo que está por cobrar
**para** saber qué cuota está vencida, cuánto se debe y a quién le pagó el cliente.

## Contexto en el prototipo

- Detalle de la póliza (HU-013): la pestaña «Bitácora de cobro» (HU-029) pasa a «Cartera y
  cobro» con el plan de cuotas encima de la bitácora; el resumen muestra la periodicidad.
- Asistente de emisión (`/polizas/nueva`, HU-014) y de renovación (HU-016): el paso 3 pide la
  periodicidad del pago.
- Menú lateral: nueva sección **Cobros** (grupo Operación) con la página **Por cobrar**
  (`/cobros`), como el listado de pólizas (HU-012).
- Bandeja «Requiere tu atención» (HU-022) y avisos al cliente (HU-026).

## Criterios de aceptación

### CA-1 — Periodicidad al emitir
**CUANDO** el asesor emite una póliza de 12 meses con periodicidad «Mensual»
**ENTONCES** la póliza queda Mensual (forma de pago Fraccionado) con 12 cuotas; por omisión la periodicidad es Única (contado) y la renovación hereda la de la póliza de origen.

### CA-2 — Plan de cuotas exacto
**CUANDO** se genera el plan de una póliza Trimestral de 12 meses con total $ 1.000.001
**ENTONCES** hay 4 cuotas de $ 250.000, $ 250.000, $ 250.000 y $ 250.001; la primera vence 30 días después del inicio y cada una tres meses después de la anterior.

### CA-3 — Regeneración sin tocar lo pagado
**CUANDO** un anexo sube el total de una póliza con la primera cuota pagada, o quien edita la póliza cambia su periodicidad
**ENTONCES** la cuota pagada conserva su valor y su pago, lo pendiente se reparte en las cuotas sin abonos y la suma es el nuevo total.

### CA-4 — Estado de la cuota
**CUANDO** una cuota venció hace 10 días y tiene un abono
**ENTONCES** se ve «Vencida · 10 días» con su saldo; los demás estados son Pagada, Parcial y Pendiente.

### CA-5 — Pago aplicado a cuotas con quién lo recibió
**CUANDO** Cobros registra un pago recibido por AMER en transferencia por más del valor de la primera cuota
**ENTONCES** la primera queda Pagada, la segunda Parcial y la bitácora dice «Recibió AMER · Transferencia · Cuotas 1 y 2»; también se puede registrar un pago recibido por la aseguradora directamente y elegir la cuota a abonar.

### CA-6 — Cartera en la póliza
**CUANDO** un usuario con `cobros.ver` abre «Cartera y cobro»
**ENTONCES** ve las cuotas (1/12 … 12/12) con vencimiento, valor, pagado, saldo y estado, los totales, las cuotas vencidas y su saldo, y el estado de cobro «En mora» si alguna cuota venció.

### CA-7 — Por cobrar
**CUANDO** Cobros abre Cobros → Por cobrar
**ENTONCES** ve las cuotas con saldo de las pólizas no canceladas, de la que vence primero, con cuota, póliza y ramo, cliente, aseguradora, vencimiento, valor, saldo, estado y días de mora; busca por póliza, cliente o documento, filtra por estado, aseguradora, vendedor y rango de vencimiento, ve los totales y abre la cartera de la póliza; sin barra horizontal desde 1280 px.

### CA-8 — Importación y bases existentes
**CUANDO** se importa desde SoftSeguros o se corre `generar_cuotas --aplicar` sobre una base ya importada
**ENTONCES** cada póliza toma la periodicidad del origen (o la de su forma de pago) y queda con sus cuotas pendientes, sin pagos inventados; una segunda corrida no cambia nada.

### CA-9 — Bandeja y avisos
**CUANDO** una póliza vigente tiene cuotas vencidas
**ENTONCES** la bandeja de quien registra cobros muestra la fila «Cobro» con «N cuotas vencidas · saldo $ X» (el asesor no la recibe); con la ventana de cobro configurada, el cliente recibe el aviso «cobro por vencer» de cada cuota.

## Reglas de negocio

- RN-1 — Periodicidades: Única (contado), Anual, Semestral, Trimestral, Bimestral y Mensual.
  Número de cuotas = meses de vigencia ÷ meses del periodo, redondeado (mínimo 1); Única = 1.
- RN-2 — Cada cuota vence 30 días después del inicio de su periodo (art. 1066 del Código de
  Comercio: la prima se paga dentro del mes siguiente).
- RN-3 — Valores al peso con redondeo a la mitad hacia arriba; el residuo va en la última cuota;
  la suma es exactamente el total a pagar. Sin valor por cobrar, sin cuotas.
- RN-4 — El estado de la cuota se calcula contra hoy (no se guarda): Pagada → Vencida →
  Parcial → Pendiente. Las cuotas de una póliza Cancelada no se cobran.
- RN-5 — Al cambiar el total o la periodicidad sólo se rehacen las cuotas sin abonos; nunca se
  borra ni se rebaja lo pagado. Si el total baja por debajo de lo pagado, la diferencia es saldo a
  favor del cliente (la devolución es de una HU futura).
- RN-6 — Un pago no excede el saldo de la póliza (HU-029 RN-3), registra quién lo recibió (AMER o
  la aseguradora) y el medio (efectivo, transferencia, consignación, tarjeta, link de pago de la
  aseguradora u otro), y se aplica a las cuotas más antiguas o primero a la cuota elegida. Los
  pagos anteriores a esta HU quedan con quién recibió «Sin dato».
- RN-7 — `ESTADO CARTERA` del origen nunca crea pagos: «Pendiente por pagar» y «Sin pagos
  Asignados» dejan las cuotas pendientes. Sin periodicidad de origen: Contado → Única;
  Financiado y Fraccionado → Mensual.
- RN-8 — Permisos (matriz de HU-020, sin acciones nuevas): `cobros.ver` ve la sección Cobros y la
  cartera; `cobros.registrar` registra pagos; cambiar la periodicidad exige `polizas.editar` sobre
  la póliza.

## Datos y API (Django Ninja)

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/polizas/{id}/cobros` | Estado, saldo, cuotas (`cuotas`, `cuotas_vencidas`, `saldo_vencido`, `periodicidad`), gestiones y pagos con `recibido_por`, `medio` y `aplicaciones` |
| POST | `/api/polizas/{id}/pagos` | `valor`, `fecha`, `referencia`, `recibido_por` (`amer`/`aseguradora`), `medio`, `cuota_id` opcional |
| PUT | `/api/polizas/{id}/periodicidad` | `{periodicidad}`; regenera las cuotas sin abonos (403 sin edición, 409 cancelada) |
| GET | `/api/cobros/por-cobrar` | `q`, `estado` (vencida/parcial/pendiente), `aseguradora`, `vendedor`, `desde`, `hasta`, `pagina`, `tam` |
| POST | `/api/polizas`, `/api/polizas/con-documentos`, `/renovar…` | Campo opcional `periodicidad` |

Comando: `python manage.py generar_cuotas` (simulación) y `--aplicar`. Configuración:
`NOTIFICACIONES_VENTANAS_COBRO_DIAS` (vacía por omisión = sin avisos de cobro).

## Hecho cuando

- [x] Unitarias: número de cuotas y vencimientos, reparto exacto (bordes y propiedad), estado y
  mora, regeneración (anexo, periodicidad, saldo a favor), pagos aplicados con quién recibió,
  Por cobrar con filtros y permisos, importación, comando, avisos y migración de ida y vuelta.
- [x] E2E `e2e/specs/hu-033-cuotas-cartera.spec.ts`: un `test()` por escenario de la spec.
