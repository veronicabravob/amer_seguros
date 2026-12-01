# Backlog priorizado por épicas — AMER Pólizas

## Cómo se priorizó

Cuatro criterios, en este orden:

1. **Dependencia técnica** — nada se construye antes que aquello que lo habilita (sin acceso no hay módulos; sin catálogos no hay pólizas).
2. **Valor para la operación** — primero lo que la agencia usa todos los días: pólizas y clientes.
3. **Riesgo** — lo que puede salir mal (cálculo de prima y comisiones, permisos) se aborda temprano, cuando queda tiempo para corregir.
4. **Demostrabilidad** — cada épica debe terminar en algo con lo que una persona pueda **interactuar**, no en una capa técnica invisible.

El cuarto criterio manda sobre el resto: si una épica no produce pantalla usable, se reparte
entre las que sí.

## Regla de cierre de épica (Definition of Done)

Una épica se da por cerrada sólo cuando:

- [ ] Todas sus HU tienen sus escenarios implementados y verificados.
- [ ] `pytest` pasa con cobertura ≥ 80 % en la lógica de negocio nueva.
- [ ] La suite de Playwright de la épica pasa **y** la suite de regresión completa sigue en verde.
- [ ] Hay evidencia: video y capturas de los escenarios principales en `e2e/evidencia/`.
- [ ] El cambio de OpenSpec está archivado (`/opsx:archive`) y las specs quedaron actualizadas.
- [ ] La rama está mezclada a `develop` mediante PR revisado.

## Mapa de épicas

| # | Épica | HU | Entregable interactivo | Depende de | Tamaño |
|---|---|---|---|---|---|
| E0 | Fundación y acceso | HU-001, HU-002, HU-003 | Pantalla de login real; al entrar, el nombre y rol vienen de la base de datos y la búsqueda superior consulta la API | — | M |
| E1 | Catálogos maestros | HU-004 … HU-007 | Módulo Configuración operando contra la API: crear una aseguradora, un ramo, una cobertura y una sede y verlos en pantalla | E0 | L |
| E2 | Usuarios y permisos | HU-019, HU-020 | Crear un usuario asesor, entrar con él y comprobar que no ve Configuración | E0, E1 | M |
| E3 | Clientes | HU-008 … HU-011 | Alta de un cliente persona y uno empresa, búsqueda, ficha con sus pólizas y cambio de estado | E1 | L |
| E4 | Pólizas — consulta | HU-012, HU-013 | Listado con filtros, chips y vistas tabla/tarjetas, y detalle completo por pestañas, con datos reales | E1, E3 | L |
| E5 | Pólizas — emisión | HU-014, HU-015 | Asistente de 4 pasos que emite una póliza y muestra su liquidación correcta | E4 | XL |
| E6 | Vendedores y comisiones | HU-017, HU-018, HU-016 | Alta de vendedor con su esquema, renovación de una póliza y consulta de comisiones del periodo | E5 | L |
| E7 | Tablero y alertas | HU-021, HU-022, HU-023, HU-038 | Tablero de una pantalla con indicadores de negocio, producción, renovaciones, cartera por edades y «Para hoy» | E4, E5 | M |
| E8 | Operación masiva y comunicaciones | HU-024, HU-025, HU-026 | Selección múltiple con exportación a Excel y aviso automático de vencimiento | E4, E3 | M |
| E9 | Expediente de la póliza y del cliente | HU-027 … HU-032 | Pestañas de anexos, archivos, bitácora de cobro, siniestros e historial con datos reales, y archivos del cliente en su ficha | E5, E3 | L |
| E10 | Cobros | HU-033 … HU-037, HU-039 | Cuotas por póliza, pagos con quién los recibió, listado Por cobrar; luego recibos y caja, por pagar a aseguradoras, comisiones por cobrar y liquidación de vendedores por lo pagado | E9, E6 | XL |
| E11 | Ajustes pedidos por AMER (30-nov) | HU-041 … HU-048 | Comercial enlazado a vendedor, exportación por fechas con prima sin IVA y ramo principal, representante legal, póliza con contrato, número único, cliente nuevo y observaciones, y cancelación con motivo | E2, E3, E5, E8 | L |

## Orden de ejecución propuesto

```
E0 ─► E1 ─► E2 ─► E3 ─► E4 ─► E5 ─► E6 ─► E7 ─► E8 ─► E9
                    └────────────► (E7 puede adelantarse si se necesita demo temprana)
```

## Detalle por épica

### E0 — Fundación y acceso · *Must*
**Por qué primero:** sin autenticación no hay usuario, sin usuario no hay auditoría ni permisos, y
todo lo demás quedaría por rehacer.
**Alcance:** proyecto Django + Django Ninja, base de datos, modelo de usuario, login/logout,
`GET /me`, protección de rutas en el frontend, semilla de datos anonimizados.
**Demo:** entrar con dos usuarios distintos y ver su nombre y rol en la barra lateral.
**Riesgo:** manejo del token en el frontend. **Mitigación:** definirlo en el `design.md` del cambio.

### E1 — Catálogos maestros · *Must*
**Por qué:** pólizas, clientes y comisiones dependen de aseguradoras, ramos, sedes y catálogos simples.
**Demo:** crear un ramo con dos aseguradoras y verlo reflejado en el selector del asistente de póliza.

### E2 — Usuarios y permisos · *Must*
**Por qué aquí:** ya existen sedes (E1) y hace falta antes de exponer módulos con datos sensibles.
**Demo:** el mismo sistema visto por un administrador y por un asesor.

### E3 — Clientes · *Must*
**Por qué:** es el registro que más se usa a diario y es prerrequisito de la emisión.
**Demo:** alta de cliente desde el modal de tipo hasta su ficha con pólizas.

### E4 — Pólizas, consulta · *Must*
**Por qué:** entrega valor inmediato aun antes de poder emitir desde el sistema.
**Demo:** filtrar "Por vencer", abrir una póliza y recorrer sus pestañas.

### E5 — Pólizas, emisión · *Must*
**Por qué:** es el corazón del producto y el mayor riesgo de cálculo.
**Demo:** emitir una póliza completa y comparar su liquidación contra un cálculo hecho a mano.
**Riesgo:** aritmética de prima, IVA y comisión. **Mitigación:** HU-015 con pruebas unitarias de borde antes de la interfaz.

### E6 — Vendedores y comisiones · *Should*
**Demo:** liquidar el periodo de un vendedor y renovar una póliza heredando sus datos.

### E7 — Tablero y alertas · *Should*
**Demo:** el tablero deja de mostrar números fijos y la bandeja lleva a renovar en un clic.
**HU-038 (Must, pedido del cliente):** el cliente rechazó la bandeja larga: el tablero se renueva
con primas y comisiones del mes, cartera por cobrar y por edades, renovaciones a 30/60/90 días,
composición de la cartera vigente y un resumen «Para hoy» de conteos con enlace al listado.

### E8 — Operación masiva y comunicaciones · *Should*
**Demo:** seleccionar cinco pólizas por vencer, exportarlas y disparar el aviso al cliente.

### E9 — Expediente de la póliza · *Could*
**Demo:** cargar la póliza firmada, registrar una gestión de cobro y ver todo en el historial.
**HU-031 (Should):** adjuntar la cédula, el RUT y demás documentos en la ficha del cliente,
reutilizando el almacenamiento y la validación de HU-028.
**HU-032 (Must, pedido del cliente):** documentos obligatorios por ramo principal (en autos: la
póliza, la tarjeta de propiedad y la cédula), exigidos al emitir y renovar y señalados como
«Documentos pendientes» en las pólizas existentes.

### E10 — Cobros · *Must* (pedido del cliente, migración desde SoftSeguros)
**Por qué:** la agencia deja SoftSeguros y necesita su cartera: qué cuota se debe, quién recibió
cada pago (AMER o la aseguradora directo) y qué se le debe a cada aseguradora.
**HU-033 (Must):** periodicidad y plan de cuotas, pagos aplicados a cuotas con quién recibió,
cartera en la póliza y listado Por cobrar; importación y comando `generar_cuotas`. Su diseño
fija el modelo de datos de toda la épica.
**HU-039 (Must):** comando `importar_cartera` que deja la cartera igual al listado «Por cobrar»
del sistema anterior: las pólizas listadas deben sus cuotas listadas y las demás importadas
quedan pagadas con un pago «Sin dato» del sistema anterior (sin recibos, giros ni comisiones).
**HU-034 (Must, implementada):** recibo de caja con consecutivo por sede por cada pago recibido por
AMER, recibo imprimible, anulación con pago de reverso y cuadre de caja diario por sede.
**HU-035 (Must, implementada):** por pagar a aseguradoras: saldo por girar de cada aseguradora
(sólo lo recibido por AMER), giros parciales o de todo lo pendiente con comprobante, giro neto de
comisión y saldo a favor por recibos anulados después de girar.
**HU-036 (Should, implementada):** comisiones por cobrar a las aseguradoras: comisión neta causada
al pagarse cada cuota (por AMER o la aseguradora directo, sin los pagos del sistema anterior),
cobrada por pagos de comisiones o retenida en giros netos, pagos parciales o de todo lo pendiente
con comprobante y anulación, sólo para el Administrador.
**HU-037 (pendiente):** liquidación de vendedores configurable (por emisión o sólo lo pagado).

### E11 — Ajustes pedidos por AMER (30-nov) · *Must* (documento «Comentarios de app AMER» y audio)
**Por qué:** AMER empezó a usar la app con sus cuentas y encontró bloqueos y faltantes del día a día.
**HU-041 (Must, bloqueante, implementada):** una cuenta de Asesor comercial sin vendedor enlazado no puede emitir
pólizas (el asistente exige vendedor y sólo ofrece el de su cuenta). Enlazar o crear el vendedor
desde la cuenta del usuario y avisar con claridad en el asistente.
**HU-042 (Must, implementada):** exportar pólizas por rango de fechas (desde/hasta) con prima neta antes de IVA,
IVA, prima con IVA y ramo principal.
**HU-043 (Should, implementada):** representante legal de la empresa: nombre, cédula y fecha de nacimiento.
**HU-044 (Must, implementada):** emisión de póliza: documento «Contrato», número de póliza único con enlace a la
existente para subir allí los anexos, crear el cliente sin salir del asistente y observaciones.
**HU-045 (Must, implementada):** cancelar una póliza vigente con motivo del catálogo y observación,
devolución de prima a prorrata y reactivación.

**HU-046 (Must, en revisión del desarrollador, rama aparte sin fusionar):** estabilidad del
backend: tiempos límite de BD, S3 y correo, correo fuera de la petición, chequeo de salud.
**HU-047 (Must, implementada):** filtros de selección múltiple con búsqueda y exclusión, iguales
en toda la aplicación (también en el tablero y en la exportación).
**HU-048 (Must, implementada):** validación de campos y límites de entrada (422 en vez de 500,
importaciones que no se caen por una fila, límites en los formularios).

## Qué queda fuera de este backlog (por ahora)

- Integración con las plataformas de las aseguradoras.
- Facturación electrónica y conciliación bancaria.
- Aplicación móvil.
- Portal de autogestión para el cliente final.
