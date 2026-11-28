## Context

- `Poliza` ya tiene `estado` (Vigente, Cancelada, **Renovada**), `es_renovacion`, `poliza_origen`
  (con `related_name="renovaciones"`) y `renovable` (HU-012 D1). El listado ya muestra RENOV.
- HU-014 dejó `emision.crear_poliza` (validaciones, liquidación, alta y bitácora) y
  `services.exigir_edicion` para Editar y Renovar (HU-020: el asesor sólo las suyas).
- HU-018 congela la comisión del vendedor con el porcentaje del año de vigencia, que sigue la
  cadena `poliza_origen`.
- El catálogo de motivos (HU-006) tiene `MotivoPoliza.no_renovacion`.

## Goals / Non-Goals

**Goals:** renovar desde el detalle con el asistente precargado, enlazar y cerrar la anterior,
bloquear y explicar cuando no se puede.

**Non-Goals:** renovación masiva (HU-024), aviso al cliente (HU-026), pantalla para registrar el
motivo de no renovación (ver D3), la bandeja del tablero (HU-022, E7).

## Decisions

### D1 — Número de la renovación (decisión abierta 1)

La renovación lleva **número propio**, el que asigna la aseguradora: el asistente lo deja vacío y
obligatorio, y aplica la unicidad por aseguradora de HU-014 RN-1 sin excepciones. La cadena se
sigue por `poliza_origen`, no por el número.

### D2 — Estado de la póliza anterior (decisión abierta 2; CA-3)

Al emitir la renovación, la póliza de origen pasa a `estado = Renovada` (estado propio ya previsto
en HU-012 D1) y deja un evento `cambiar_estado` en su bitácora. Consecuencias: sale de los chips
Vigente / Por vencer / Vencida (sólo cuentan `estado = Vigente`), sigue en "Todas", y
`Poliza.objects.en_vigor` la excluye, que es lo que usará la bandeja "Requiere tu atención"
(HU-022).

### D3 — Motivo de no renovación (decisión abierta 3; CA-4)

Campo nuevo `Poliza.motivo_no_renovacion` (FK a `catalogos.MotivoPoliza`, nulo, limitado a los
motivos con "No renovación"). En este cambio sólo se lee: bloquea la renovación y se muestra como
explicación. Registrarlo desde la interfaz queda como punto de extensión (acciones masivas HU-024
o edición de póliza); hoy se registra por la base o la semilla.

### D4 — Cuándo se puede renovar (RN-3, CA-4)

`renovacion.disponibilidad(poliza)` responde `{disponible, motivo}` en este orden:
1. `renovable = false` → "La póliza está marcada como no renovable".
2. Con motivo de no renovación → "La póliza tiene un motivo de no renovación: <motivo>".
3. Ya tiene una renovación → "La póliza ya fue renovada por la <número>".
4. `estado` distinto de Vigente (Cancelada, Renovada) → "Sólo se renuevan pólizas vigentes…".
5. Vencida hace más de 30 días → "Venció hace más de 30 días: requiere una emisión nueva".

Una Vigente, Por vencer o Vencida hace 30 días o menos se puede renovar. El detalle trae
`renovar: {disponible, motivo}` (no `renovacion`, que ya es la marca RENOV); la acción "Renovar" sólo aparece a quien puede editar la
póliza (HU-020) y, si no está disponible, se muestra deshabilitada con el motivo.

### D5 — Vigencia propuesta (RN-1)

Inicio = día siguiente al fin de la anterior; fin = inicio + los mismos meses calendario de la
anterior (`sumar_meses`: si el día no existe en el mes de llegada se usa el último, así un 29 de
febrero + 12 meses da 28 de febrero). Se puede ajustar en el asistente ("salvo ajuste manual").

### D6 — API

| Método | Ruta | Permiso |
|---|---|---|
| GET | `/api/polizas/{id}/renovacion` | `polizas.editar` sobre esa póliza (403 si no) |
| POST | `/api/polizas/{id}/renovar` | ídem; cuerpo = `PolizaIn` de HU-014 |

`POST` valida la disponibilidad (409 `no_renovable` con el motivo) y emite por
`emision.crear_poliza(usuario, datos, request, origen=poliza)`: mismas validaciones de HU-014,
`es_renovacion = true`, `poliza_origen = origen`, liquidación con los porcentajes **vigentes** del
ramo y la aseguradora (CA-5, no los congelados del origen) y comisión del vendedor con el
porcentaje de su año siguiente (HU-018). La propuesta hereda cliente, aseguradora, ramo, riesgo,
campos del tipo, valor asegurado, prima neta anterior (como referencia editable) y el vendedor si
sigue activo.

### D7 — Cadena consultable (RN-2)

El detalle trae `poliza_origen: {id, numero}` y `renovaciones: [{id, numero}]`; el resumen muestra
"Renovación de" y "Renovada por" con enlaces. La pestaña Historial (HU-030) podrá reutilizarlos.

### D8 — Pantalla

`/polizas/{id}/renovar` reutiliza el asistente de `PolizaCreatePage.tsx` en modo renovación:
precargado con la propuesta, sin borrador (el borrador es de la emisión nueva), con la cabecera
"Renovar póliza <número>" y, al confirmar, navega al detalle de la nueva póliza (con RENOV). Si la
póliza no se puede renovar, muestra el motivo en lugar del asistente.

## Reutilización visual

`PolizaCreatePage.tsx` (asistente), `.det-hd`, `.btn`, `.tag-ren`, `.hint`, `.empty`, `.info-item`.
`data-testid`: `btn-renovar-poliza`, `poliza-no-renovable`, `renovacion-origen`,
`poliza-dato-origen`, `poliza-dato-renovada-por`.

## Risks / Trade-offs

- [Motivo sin pantalla] El motivo de no renovación sólo se puede registrar por la base hasta que
  exista la acción (HU-024 o edición).
- [Vencidas ≤ 30 días] Se interpretó RN-3 como "se pueden renovar hasta 30 días después del
  vencimiento"; confirmar con el producto.
