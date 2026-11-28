## Context

- HU-014 (design D1) dejó al vendedor de la póliza como una cuenta de usuario activa con perfil
  Administrador o Asesor comercial (`Poliza.asesor`), y `emision.asesores_asignables` lo ofrecía en
  el paso 4. HU-020 decide "sus pólizas" del asesor con ese mismo `asesor`.
- HU-015 liquida la comisión **de la agencia** (ramo × aseguradora) y la congela en la póliza.
- `config/VendedoresListPage.tsx` y `VendedorFormPage.tsx` existen sobre `mockData.ts`.
- La skill de backend prevé una app `apps/comisiones`; `ORDEN_APPS` del comando `seed` ya la nombra.

## Goals / Non-Goals

**Goals:** vendedor real con su esquema, listo para que HU-018 liquide y HU-016 elija el
porcentaje del año; el asistente de emisión asigna vendedores.

**Non-Goals:** el cálculo de la comisión del vendedor (HU-018), pagos o cuentas de cobro, alta de
la cuenta de usuario desde el vendedor.

## Decisions

### D1 — Vendedor y usuario: entidades separadas, enlace opcional (decisión abierta 1)

`Vendedor` es un registro propio (`apps.comisiones.models.Vendedor`) con `usuario` opcional
(`OneToOneField` a `Usuario`, `SET_NULL`). Hay vendedores sin cuenta (agencias asociadas,
externos) y cuentas sin vendedor (Cobros, Recepción).

- La póliza guarda `vendedor` (FK `PROTECT`, nula para pólizas heredadas) **y** sigue guardando
  `asesor` (la cuenta dueña). Al emitir: `asesor = vendedor.usuario` si está enlazado; si no, quien
  emite. Así HU-020 ("el asesor edita sólo las suyas") no cambia.
- Paso 4 (`GET /api/polizas/vendedores`, permiso `polizas.crear`): el Administrador ve todos los
  vendedores **activos**; el Asesor comercial sólo el vendedor activo enlazado a su cuenta. El
  backend lo vuelve a comprobar al emitir (`vendedor_id` fuera de esa lista → 422).
- Sin `vendedor_id`, se usa el vendedor activo enlazado a quien emite; si no hay → 422
  `vendedor_id` ("El vendedor asignado debe ser un vendedor activo"). El asistente lo exige, como
  exigía el asesor.
- `GET /api/polizas/asesores` y el campo `asesor_id` de la emisión se retiran (sólo los usaba el
  asistente).

### D2 — Modelo

`Vendedor(ModeloAuditable)`: `nombre` (+`nombre_normalizado`), `tipo_persona` (Natural /
Jurídica), `tipo_documento` (C.C., C.E., NIT, Pasaporte), `documento` (+`documento_normalizado`,
**único**: CA-2), `celular`, `correo`, `cuenta_bancaria`, `sede` (FK obligatoria, `PROTECT`: RN-3),
`pct_comision`, `base_comision`, `pct_iva` (19 por defecto), `pct_retencion`, `pct_retencion_ica`,
`es_agencia`, `comisiones_por_anio`, `activo`, `usuario`.

`ComisionAnualVendedor(vendedor, anio ≥ 1, pct)`, único por `(vendedor, anio)`.

Porcentajes `DecimalField(5, 2)` con `validar_porcentaje` (RN-1: 0–100, dos decimales).

### D3 — Documento según el tipo de persona (CA-3)

- Jurídica ⇒ `tipo_documento` debe ser NIT y se normaliza con `catalogos.nit.normalizar_nit`
  (formato `NNN.NNN.NNN-D` y dígito de verificación DIAN). Otro tipo → 422 en `tipo_documento`.
- Natural ⇒ NIT no permitido (422); C.C./C.E./Pasaporte se guardan sin espacios sobrantes.
- `es_agencia` sólo con Jurídica: Natural con `es_agencia = true` → 422 en `es_agencia`. La
  pantalla deshabilita el interruptor con Natural.
- Unicidad sobre el documento normalizado (sólo letras y dígitos), sin importar el tipo:
  `409 documento_duplicado` "Ya existe un vendedor con este documento".

### D4 — Base de cálculo (CA-4; decisión abierta 4)

`base_comision`: `prima_neta` ("Prima neta"), `agencia_con_deducciones` ("Comisión agencia con
deducciones": la comisión neta de la agencia tras retenciones, HU-015) y `agencia_sin_deducciones`
("Comisión agencia sin deducciones": la comisión bruta de la agencia). Una sola regla de
precedencia: la comisión de la **agencia** sale del ramo × aseguradora (HU-015) y la del
**vendedor** del esquema del vendedor sobre la base elegida; ninguna sobrescribe a la otra. El
cálculo lo hace HU-018.

### D5 — Porcentaje por año de vigencia (CA-5; decisión abierta 2)

"Año de vigencia" = posición de la póliza en su **cadena de renovaciones**: 1 la emisión original,
2 su primera renovación, etc. (`polizas.services.anio_de_vigencia`, sigue `poliza_origen`).
`pct_para_anio(vendedor, anio)`:

- sin "comisiones diferentes por año" → `pct_comision`;
- con la marca → el porcentaje del mayor año definido ≤ `anio` (el último definido rige en
  adelante); si `anio` es anterior a todos los definidos → `pct_comision`.

Con la marca activa se exige al menos un año (422 `comisiones_anuales`) y años sin repetir.

### D6 — Inactivación (decisión abierta 3; RN-2)

Interruptor "Activo" en el formulario y `PATCH /api/vendedores/{id}/estado`. El listado tiene
pestañas Activos / Inactivos (`?activo=`). Un vendedor inactivo no aparece en el paso 4 y no se
puede asignar (422); las pólizas que ya tiene no cambian.

### D7 — API y permisos

| Método | Ruta | Permiso |
|---|---|---|
| GET | `/api/vendedores?q=&activo=` | `vendedores.ver` |
| POST | `/api/vendedores` | `vendedores.gestionar` |
| GET/PUT | `/api/vendedores/{id}` | `vendedores.ver` / `vendedores.gestionar` |
| PATCH | `/api/vendedores/{id}/estado` | `vendedores.gestionar` |

Ambos permisos sólo para el Administrador (el esquema de comisión es dato de comisiones, HU-020
RN-2). La búsqueda (CA-6) compara `nombre_normalizado` y `documento_normalizado` (`79.100` encuentra
`79.100.206`). Cada alta, edición y cambio de estado deja evento en la bitácora.

### D8 — Semilla

Los vendedores del prototipo anonimizados (documentos ficticios con DV válido para los NIT). Dos
enlazados a cuentas: "Laura Gómez" (Duitama, Administradora) y "Carlos Rincón" (Tunja, Asesor). El
orden de `seed` pasa a `… clientes, comisiones, polizas` para que la semilla de pólizas asigne el
vendedor por la cuenta del asesor.

## Reutilización visual

Pantallas existentes, sin componentes nuevos: `.pagehd`, `Tabs`, `.toolbar`, `.tb-search`,
`.tblwrap`, `.tbl`, `.cli-row`, `.tp`, `agFlag`, `.cf-bar`, `.cf-grid`, `.fsec`, `.fgrid`, `.field`,
`.inp`, `Switch`, `.trow`. La tabla de porcentajes por año es una `.tbl` dentro del formulario.
`data-testid`: `campo-base_comision`, `switch-es-agencia`, `vendedor-anio-fila`.

## Risks / Trade-offs

- [Cuenta sin vendedor] Un Asesor comercial sin vendedor enlazado no puede emitir hasta que el
  Administrador le enlace uno. Se prefirió a crear vendedores implícitos.
- [Pólizas heredadas] Las anteriores a la migración quedan sin vendedor (HU-018 CA-3 lo cubre); la
  semilla las completa en desarrollo.
