## Context

- HU-012 dejó `Poliza`, `services.registrar_alta(usuario, poliza)` (guarda, deja el evento y
  convierte al Prospecto en Cliente si la póliza queda en vigor) y la marca NUEVA calculada por la
  fecha de expedición. HU-013 dejó `exigir_edicion(usuario, poliza)`.
- HU-015 dejó `services.calcular_liquidacion(usuario, datos)` y `POST /api/polizas/liquidar`.
- HU-020: `polizas.crear` para Administrador y Asesor; `polizas.editar` del Asesor sólo sobre las
  propias; `comisiones.ver` sólo para el Administrador.
- La restricción `polizas_numero_unico_por_aseguradora` ya existe sobre el número normalizado.

## Goals / Non-Goals

**Goals**: asistente conectado, validaciones replicadas en el backend, total del backend,
emisión por `registrar_alta`, borrador recuperable.

**Non-Goals**: editar o renovar (HU-016), vendedor como entidad (HU-017), asegurado distinto del
tomador, beneficiario oneroso y forma de pago desde el asistente (se emiten con los valores por
defecto: asegurado = tomador, sin beneficiario, Contado).

## Decisions

### D1 — Vendedor asignado (decisión abierta 1 del brief: opción b)

El "vendedor" es un **usuario activo con rol Asesor comercial o Administrador**
(`GET /api/polizas/asesores`). El Asesor sólo puede asignarse a sí mismo (la lista le trae sólo su
cuenta y el backend lo exige con `exigir_edicion`: quien emite debe poder editar lo que emite); el
Administrador elige a cualquiera. La sede de la póliza es la del asesor asignado. Cuando llegue
HU-017, el vendedor se enlaza al usuario sin cambiar este contrato.

### D2 — Validaciones (RN-1, RN-2, RN-3; CA-2, CA-3, CA-4, CA-5)

`emision.crear_poliza` valida todo aunque el asistente ya lo haya hecho:

- Obligatorios: número, cliente, aseguradora, ramo, fechas de inicio y fin, prima neta y, por
  tipo: Individual → riesgo; Colectiva → tipo de colectivo y número de asegurados (≥ 1);
  Agrupadora → criterio de agrupación (el nº de pólizas a agrupar es opcional). `422` con el campo.
- Cliente existente, no borrador y no Inactivo; aseguradora y ramo activos y el ramo asociado a la
  aseguradora (tiene comisión configurada); asesor activo con rol Asesor o Administrador. `422`.
- Vigencia: fin posterior al inicio ("La fecha de fin debe ser posterior al inicio"); expedición no
  posterior al inicio. Si no llega, la expedición es hoy, o el inicio si empieza antes de hoy.
- Número único por aseguradora sin mayúsculas, acentos ni espacios dobles → `409
  numero_duplicado` en `numero`. `GET /api/polizas/validar-numero?num=&aseguradora=` responde
  `{disponible, mensaje}` para avisar antes de guardar (el asistente lo consulta al salir del
  paso 1).

### D3 — Emisión (CA-7)

`POST /api/polizas` crea la póliza en estado **Vigente** (ciclo de vida guardado; la vigencia por
fechas la sigue calculando HU-012 aunque el inicio sea futuro: decisión abierta 4), con
`es_renovacion = false`, la liquidación de HU-015 en modo neta (D8 de HU-015: el % de comisión
sólo lo ajusta quien tiene `comisiones.ver`) y pasa por `registrar_alta`. Borra el borrador del
usuario. Responde `201` con el detalle (`PolizaDetalleOut`). El asistente navega a `/polizas`,
donde la póliza aparece primera (orden por expedición) con NUEVA.

### D4 — Total estimado (CA-6; decisión abierta 2)

El paso 3 llama a `POST /api/polizas/liquidar` con 300 ms de retardo y cancela la petición
anterior. No hay aritmética en el cliente. "Total estimado (IVA incluido)" es el total a pagar
(prima neta + gastos + IVA). Los porcentajes y los gastos se muestran con la propuesta del backend
y se pueden ajustar (RN-4); el % IVA queda bloqueado en 0 si el ramo no aplica IVA; el % de
comisión sólo lo ve y ajusta el Administrador.

### D5 — Borrador (CA-8; decisión abierta 3)

- Un borrador por usuario (`BorradorPoliza`: usuario único, `datos` JSON, `paso`, fecha). Privado:
  nadie más lo ve. Vive hasta que se emite la póliza o se descarta; no caduca.
- Autoguardado: 1 s después del último cambio (`POST /api/polizas/borrador`); la marca "Borrador
  guardado" aparece sólo tras guardarse.
- Al abrir `/polizas/nueva` con un borrador, el asistente lo ofrece ("Retomar" o "Descartar") y no
  autoguarda hasta que se decide, para no pisarlo.
- El borrador no se valida: guarda lo escrito tal cual.

### D6 — Pantalla

- Se conserva el diseño del prototipo (`.c2-*`, `.fgrid`, `.field`, `.sum`, `.c2-tot`).
- El índice deja ir a los pasos ya completados o al siguiente al actual; "Siguiente sección" valida
  el paso y marca con `.err` y `hint err` los campos que faltan.
- Cliente: buscador sobre `GET /api/clientes?q=` que excluye Inactivos; `?cliente=<id>` lo trae
  preseleccionado. Aseguradoras activas; ramos activos asociados a la aseguradora elegida.
- El "Estado" del paso 2 queda fijo en Vigente (CA-7).
- Un error del API con campo lleva al paso del campo y lo marca.
- `data-testid`: `paso-<n>`, `paso-actual`, `btn-siguiente`, `btn-anterior`,
  `btn-confirmar-poliza`, `poliza-tipo-<Tipo>`, `campo-<campo>`, `error-<campo>`,
  `cliente-opcion`, `total-estimado`, `borrador-estado`, `borrador-aviso`,
  `btn-retomar-borrador`, `btn-descartar-borrador`, `resumen-<dato>`.

## Risks / Trade-offs

- [Vendedor = usuario] Provisional hasta HU-017; el asesor sólo se asigna a sí mismo.
- [Riesgo obligatorio en Individual] El prototipo no lo marca obligatorio; se exige porque
  identifica el riesgo asegurado (placa, dirección, contrato). Fácil de relajar.
- [Asegurado, beneficiario y forma de pago] no se capturan en el asistente del prototipo; quedan
  con los valores por defecto hasta la edición (HU-016).
