## Context

- HU-012 creó `Poliza` con su liquidación guardada, las partes (tomador, asegurado, relación),
  el beneficiario oneroso, la sede y el asesor asignado, y `services.polizas_visibles(usuario)`.
- Cada alta deja un evento en `apps.core.models.Bitacora` con `entidad = "polizas.Poliza"`.
- `ClienteDetailPage` ya resolvió la actividad leyendo la bitácora (`EventoOut` de clientes).

## Goals / Non-Goals

**Goals**
- Detalle de sólo lectura con resumen, valores, partes, actividad y contadores reales.
- Comisión visible sólo para `comisiones.ver`; Editar y Renovar sólo para quien puede editar esa
  póliza concreta.
- Volver al listado sin perder los filtros; id inexistente sin error técnico.

**Non-Goals**
- Contenido de Anexos, Archivos, Bitácora de cobro, Historial y Siniestros (HU-027..030): las
  pestañas existen con su contador.
- Calcular la liquidación (HU-015) o editarla; la acción Descargar (sin criterios).

## Decisions

### D1 — `GET /api/polizas/{id}` (`polizas.ver`)

Se consulta sobre `polizas_visibles(usuario)`: un id inexistente responde `404 no_encontrado`.
(Decisión del producto 2026-11-27: todo perfil ve todas las sedes, así que una póliza de otra
sede ya no responde 404; la regla provisional "otra sede → 404" quedó descartada.) Respuesta `PolizaDetalleOut` = `PolizaFilaOut` +

- `fecha_expedicion`, `renovable`, `forma_pago`, `asesor_id`, `sede`;
- `tomador` y `asegurado`: `{id, nombre, tipo_documento, documento, tipo_persona}` (el asegurado
  es el tomador cuando no se registró otro), `relacion`;
- `beneficiario`: `{aplica, nombre, documento, en_remision}`;
- `liquidacion`: `{prima_neta, gastos_expedicion, pct_iva, valor_iva, prima_total, total_pagar,
  valor_asegurado, pct_comision, valor_comision}`;
- `contadores`: `{anexos, archivos, siniestros}`;
- `puede_editar`.

`tipo_persona`: "Natural" para un cliente Persona, "Jurídica" para Empresa y Consorcio.

### D2 — Valores liquidados (CA-2)

Se muestran los valores **guardados** con la póliza (HU-015 RN-3), no se recalculan. La tarjeta
lateral muestra prima anual (IVA incluido), prima neta, gastos, IVA con su porcentaje, comisión con
su porcentaje, valor asegurado y total a pagar. Son coherentes por construcción de la
liquidación: neta + IVA de la prima = prima anual; total = neta + gastos + IVA. Dinero con `fmt()`.

### D3 — Comisiones (HU-020 RN-2)

`pct_comision` y `valor_comision` son `null` para quien no tiene `comisiones.ver` (sólo el
Administrador la tiene). La pantalla oculta la fila cuando llegan `null`: no la muestra vacía.

### D4 — Edición sólo de las propias (HU-020 CA-2)

`puede_editar = puede(usuario, "polizas.editar", propietario_id=asesor_id or 0)`: el
Administrador puede con todas; el asesor sólo con las suyas (una póliza sin asesor no es de
nadie); Cobros y Recepción con ninguna. `services.exigir_edicion(usuario, poliza, request)` llama a
`verificar_permiso` con el mismo propietario (403 auditado): es lo que usarán Editar (HU-014) y
Renovar (HU-016). Los botones Editar y Renovar sólo aparecen con `puede_editar`.

### D5 — Beneficiario oneroso (CA-3, CA-4; decisión abierta 2 del brief)

Mientras el ramo no tenga un atributo propio (pendiente de HU-005), "el ramo lo exige" se decide
por el ramo principal: `RAMOS_CON_BENEFICIARIO_ONEROSO = {Autos/Vehículos, Cumplimiento}` (como
el prototipo) en `services.py`. Si no aplica, `aplica = false` y la pantalla muestra "No aplica"
en el bloque; si aplica y no se registró, nombre y documento se muestran como "Sin registrar".

### D6 — Relación tomador / asegurado (decisión abierta 3)

Lista fija en el modelo (`Poliza.Relacion`): "Tomador y asegurado", Familiar, Laboral,
Contractual y Otra. El asegurado es otro cliente registrado o el mismo tomador.

### D7 — Forma de pago (decisión abierta 4)

Lista fija en el modelo (`Poliza.FormaPago`): Contado, Financiado y Fraccionado.

### D8 — Actividad y contadores (RN-3)

`GET /api/polizas/{id}/actividad` devuelve los últimos 20 eventos de la bitácora de la póliza, del
más reciente al más antiguo, con el esquema `EventoOut` de clientes. Los contadores salen de
`services.contadores(poliza)`: hoy 0 porque no existen anexos, archivos ni siniestros (punto de
extensión de HU-027, HU-028 y HU-030); la pestaña muestra el número real.

### D9 — Pantalla y navegación (CA-5, CA-6, CA-7; decisión abierta 1)

- Las pestañas cambian con estado local (`Tabs`), sin recargar; la activa queda marcada (`.on`).
- El listado pasa sus filtros en `location.state.desde` (HU-012 D7); "Volver al listado" navega a
  `/polizas` + esos filtros. Si se abrió el detalle directamente, vuelve a `/polizas`.
- Un `404` muestra "Póliza no encontrada" con enlace al listado.
- `data-testid`: `tab-<clave>`, `poliza-numero`, `poliza-estado`, `poliza-dato-<campo>`,
  `poliza-valores`, `poliza-prima-neta`, `poliza-comision`, `poliza-total`, `tomador-*`,
  `asegurado-*`, `poliza-relacion`, `beneficiario-*`, `btn-volver-polizas`,
  `poliza-no-encontrada`, `link-volver-polizas`, `actividad-item`.
- `Tabs` acepta un `testId` opcional por pestaña (cambio compatible).

## Decisiones pendientes del producto

- ~~**Alcance por sede de los perfiles distintos del Administrador**~~ — **resuelta el
  2026-11-27**: todo perfil ve las pólizas de todas las sedes (HU-012 D4); el asesor sigue
  editando sólo las suyas. Texto original, ya descartado: el
  producto sólo decidió que el Administrador ve todas las sedes. Asesor, Cobros y Recepción ven
  de forma provisional sólo las pólizas de su sede, también en el detalle (otra sede → "Póliza no
  encontrada"). Si el producto lo descarta, sólo cambia `services.polizas_visibles`.

## Risks / Trade-offs

- [Beneficiario por ramo principal] Es una regla provisional en código; si el producto la quiere
  configurable, se agrega un atributo al ramo (HU-005) y sólo cambia `beneficiario_aplica`.
- ~~[404 para otra sede]~~ Ya no aplica: desde el 2026-11-27 toda póliza de otra sede se abre en
  modo consulta.
