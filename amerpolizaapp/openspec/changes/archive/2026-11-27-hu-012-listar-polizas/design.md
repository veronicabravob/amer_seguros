## Context

- E1 dejó aseguradoras, ramos (con `comision_aplicable(ramo, aseguradora)`) y sedes; E2 la matriz
  de permisos (`polizas.ver` para todos los perfiles, `polizas.editar` del asesor sólo sobre sus
  pólizas, `comisiones.ver` sólo Administrador); E3 los clientes con funciones de pólizas que
  devuelven 0 o vacío a la espera de este cambio.
- El prototipo calcula el estado y los días en `app/src/data/helpers.ts` sobre datos fijos.
- La semilla de clientes tiene 12 clientes; la de pólizas los reutiliza.

## Goals / Non-Goals

**Goals**
- Modelo de póliza suficiente para el listado y el detalle (HU-013) sin migraciones de
  reestructuración en E5: la liquidación y las marcas de renovación ya quedan en el modelo.
- Estado de vigencia y días calculados en el backend, con casos de borde probados.
- Listado paginado del lado del servidor con conteos por chip y filtros combinables.

**Non-Goals**
- Alta, edición, renovación y cálculo de la liquidación (HU-014, HU-015, HU-016): aquí la
  liquidación sólo se **guarda** y se **muestra**.
- Búsqueda global (HU-003): el API ya acepta `q` sobre número y cliente; la normalización
  completa y la pantalla las especifica HU-003.
- Pestañas "Anexos" y "Vinculados" del listado y acciones masivas (HU-024).

## Decisions

### D1 — Modelo `Poliza` (decisión abierta 1 del brief)

`apps.polizas.models.Poliza(ModeloAuditable)`:

| Grupo | Campos |
|---|---|
| Identificación | `numero` (+ `numero_normalizado`), `tipo` (Individual, Colectiva, Agrupadora), `aseguradora`, `ramo` |
| Partes | `cliente` (tomador), `asegurado` (otro cliente o `null` = el tomador), `relacion_asegurado` |
| Operación | `sede`, `asesor` (usuario asignado), `forma_pago` (Contado, Financiado, Fraccionado) |
| Vigencia | `fecha_expedicion`, `fecha_inicio`, `fecha_fin`, `renovable`, `riesgo` |
| Ciclo de vida | `estado` (Vigente, Cancelada, Renovada), `es_renovacion`, `poliza_origen` |
| Beneficiario oneroso | `beneficiario_oneroso_nombre`, `_documento`, `beneficiario_en_remision` |
| Liquidación guardada (HU-015 RN-3) | `prima_neta`, `gastos_expedicion`, `pct_iva`, `valor_iva`, `prima_total`, `total_pagar`, `pct_comision`, `valor_comision`, `valor_asegurado` |

Reglas del modelo (`clean`): fin posterior al inicio ("La fecha de fin debe ser posterior al
inicio"), expedición no posterior al inicio y, si falta, 8 días antes del inicio (HU-013 RN-1);
valores monetarios no negativos y prima neta mayor que cero. El número es único por aseguradora
sin distinguir mayúsculas ni espacios (`polizas_numero_unico_por_aseguradora`, HU-014 RN-1).
Todas las llaves foráneas son `PROTECT`: una aseguradora, ramo, sede, cliente o usuario con
pólizas no se borra en cascada.

**Dos estados distintos.** `estado` es el ciclo de vida almacenado (lo cambian la cancelación y la
renovación de épicas posteriores). El **estado de vigencia** se calcula por fechas y sólo aplica a
las pólizas con `estado = Vigente`; una Cancelada o Renovada muestra su propio estado y no cuenta
en los chips Vigentes, Por vencer ni Vencidas (sí en Todas).

### D2 — Vigencia calculada (RN-1, RN-2, RN-3; decisión abierta 3)

`apps/polizas/vigencia.py` es puro (sin base de datos) y recibe `hoy`:

- `dias = fecha_fin − hoy`. `dias < 0` → **Vencida**; `0 ≤ dias ≤ 30` → **Por vencer**;
  `dias > 30` → **Vigente**. Una póliza que vence hoy está Por vencer.
- Avance = días transcurridos desde el inicio / días totales × 100, redondeado y acotado a 0–100
  (antes del inicio 0; después del fin 100).
- Etiqueta: "Vencida hace N días", "Vence hoy", "Vence en N días", "N días restantes", con
  singular para 1 día.

"Hoy" es `timezone.localdate()` con `TIME_ZONE = "America/Bogota"`: la hora de Colombia, no UTC.
El filtro por estado se traduce a rangos de `fecha_fin` en SQL para paginar en la base.

### D3 — Marcas NUEVA y RENOV (CA-5; decisión abierta 2)

- **RENOV**: `es_renovacion = True` (HU-016 la fija al renovar y enlaza `poliza_origen`; la
  semilla la usa sin origen para datos heredados).
- **NUEVA**: no es renovación y su `fecha_expedicion` cae en los últimos 30 días. Así una póliza
  recién emitida (HU-014 CA-7) aparece con NUEVA y la marca se apaga sola.
- El chip "Nuevas" filtra por esa misma definición.

### D4 — Alcance por perfil y sede (decisión abierta 4)

> **Decisión del producto (2026-11-27, `fix/E5-visibilidad-sedes`) — reemplaza lo de abajo:**
> todo usuario, sea cual sea su perfil, ve las pólizas de **todas las sedes**.
> `polizas_visibles(usuario)` devuelve todas las pólizas y se eliminó `ve_todas_las_sedes`.
> Los permisos de edición no cambian: el asesor edita sólo las suyas (HU-020). El texto
> siguiente queda como historia de la regla provisional, ya descartada.

`services.polizas_visibles(usuario)` es el único punto de alcance. `polizas.ver` lo tienen los
cuatro perfiles con alcance `todas` (HU-020): el asesor **ve** pólizas de otros asesores y sólo
**edita** las suyas. Por la decisión del producto, el **Administrador ve todas las sedes**; los
demás perfiles ven las pólizas de su sede (`Poliza.sede = usuario.sede`) — **decisión pendiente del producto**: sólo se decidió lo del
Administrador; la restricción por sede de los demás perfiles se aplica de forma provisional y se
cambia en `polizas_visibles` si el producto la descarta. Una cuenta sin sede
(sólo las de `createsuperuser` o heredadas: la gestión de usuarios siempre exige sede) ve todas.

### D5 — API

`GET /api/polizas?q=&estado=&aseguradora=&ramo=&pagina=&tam=` (`polizas.ver`) responde:

```json
{"resultados": [PolizaFila], "total": 4, "total_agencia": 12, "pagina": 1, "tam": 25,
 "paginas": 1, "conteos": {"todas": 12, "vigente": 6, "por_vencer": 3, "vencida": 2, "nueva": 3},
 "aseguradoras": [{"id": 1, "nombre": "…"}], "ramos": [{"id": 1, "nombre": "…"}]}
```

- `estado`: `vigente | por_vencer | vencida | nueva`. `aseguradora` y `ramo` son ids.
- `conteos` aplican todos los filtros salvo el chip (como en clientes); `total` es el total
  filtrado (RN-4) y `total_agencia` todas las pólizas visibles.
- `aseguradoras` y `ramos` son las opciones de los selectores: las que usan las pólizas visibles.
- Paginación del lado del servidor, 25 por página (máximo 100).
- `GET /api/polizas/resumen` devuelve sólo `conteos` con los mismos parámetros.
- `PolizaFila`: `id, numero, tipo, riesgo, cliente_id, cliente, documento, aseguradora_id,
  aseguradora, ramo_id, ramo, prima_total, fecha_inicio, fecha_fin, estado, estado_vigencia,
  dias_restantes, avance, etiqueta_dias, nueva, renovacion, asesor`. El listado no trae
  comisiones.
- Nombre del ramo: "Ramo principal · Subramo", o sólo el principal cuando el subramo lo repite.
- El orden es por fecha de expedición descendente: lo recién emitido arriba.

### D6 — Puntos de extensión conectados

| Dónde | Función | Ahora |
|---|---|---|
| `clientes.services` | `contar_polizas`, `anotar_conteo_polizas` | pólizas donde es tomador **o** asegurado (subconsulta, sin N+1) |
| `clientes.services` | `polizas_del_cliente` | `{id, numero, ramo, aseguradora, prima, estado}`; `prima` = prima total, `estado` = estado de vigencia; con el usuario de la petición, sólo las que puede abrir (D4) |
| `clientes.services` | `contar_polizas_emitidas` | todas, en cualquier estado |
| `clientes.services` | `contar_polizas_vigentes` | en vigor: `estado = Vigente` y `fecha_fin ≥ hoy` |
| `catalogos.services` | `contar_polizas_vigentes(aseguradora)` | en vigor de la aseguradora |
| `catalogos.services` | `contar_polizas_del_ramo` | todas las del ramo |
| `sedes.services` | `eliminar_sede` | además de usuarios, rechaza con `409 sede_con_polizas` |

Las consultas de pólizas viven en el `QuerySet` de `Poliza` (`en_vigor`, `de_cliente`), así
clientes y catálogos importan el modelo, no los servicios de pólizas (sin ciclos).
`marcar_cliente_por_poliza_vigente` la invoca `services.registrar_alta(usuario, poliza)`, el
alta común que usará HU-014 y que ya usa la semilla.

### D7 — Pantalla

- Filtros (`estado`, `aseguradora`, `ramo`, `vista`, `pagina`) en la URL: el detalle (HU-013)
  vuelve al listado con los mismos filtros y el enlace se puede compartir.
- La búsqueda viene del campo de la barra superior (`SearchContext`), igual que el prototipo.
- Las clases y la estructura del prototipo se conservan (`.chips`, `.sel`, `.seg`, `.tbl`,
  `.prow`, `.badge` + `st-vigente|st-vencer|st-vencida`, `st-off` para Cancelada o Renovada,
  `.tag-new`, `.tag-ren`, `.pager`, `.empty`).
- La casilla de selección se conserva sin acciones (HU-024) y no navega (CA-6).
- `data-testid`: `chip-*`, `poliza-filtro-aseguradora`, `poliza-filtro-ramo`,
  `vista-tabla`, `vista-tarjetas`, `poliza-fila`, `poliza-tarjeta`, `poliza-estado`,
  `poliza-dias`, `poliza-avance`, `polizas-conteo`, `polizas-vacio`, `btn-limpiar-filtros`.

### D8 — Semilla

12 pólizas del prototipo sobre los clientes, aseguradoras y ramos de las semillas existentes, con
fechas **relativas a hoy** (así los chips muestran siempre Vigentes, Por vencer, Vencidas y
Nuevas). Sedes: Duitama (asesora Laura Gómez) y Tunja (asesor Carlos Rincón). Los prospectos no
reciben pólizas vigentes para no cambiar su estado. Idempotente por (aseguradora, número).

## Risks / Trade-offs

- [Alcance por sede] Un perfil distinto de Administrador deja de ver pólizas de otras sedes:
  confirmarlo con el producto (sólo se decidió explícitamente lo del Administrador).
- [Etiqueta NUEVA por fecha de expedición] Una póliza histórica registrada hoy con expedición
  antigua no sale como NUEVA. Se prefirió la fecha de negocio a la de registro.
- [Beneficiario oneroso y ramo] La regla de qué ramo lo exige se define en HU-013.
