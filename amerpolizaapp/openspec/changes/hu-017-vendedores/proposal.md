# HU-017 — Gestionar vendedores

## Why

Lo que la agencia le paga a cada asesor o agencia asociada depende de un esquema propio:
porcentaje, base de cálculo, IVA, retenciones y, a veces, un porcentaje distinto por año de
vigencia. Hoy el "vendedor" de una póliza es una cuenta de usuario (Administrador o Asesor
comercial) sin esquema, y `config/VendedoresListPage.tsx` / `VendedorFormPage.tsx` muestran datos
de `mockData.ts`. Sin un vendedor real HU-018 no puede liquidar la comisión del vendedor ni HU-016
saber qué porcentaje aplica en cada renovación.

## What Changes

- **App nueva `apps/comisiones`** con el modelo `Vendedor` (datos, documento, contacto, cuenta,
  sede obligatoria, esquema de comisión, "es agencia", "comisiones diferentes por año", activo y
  enlace opcional a una cuenta de usuario) y `ComisionAnualVendedor` (porcentaje por año de
  vigencia).
- **Endpoints** `GET/POST /api/vendedores` y `GET/PUT /api/vendedores/{id}`, más
  `PATCH /api/vendedores/{id}/estado`; consultar con `vendedores.ver`, gestionar con
  `vendedores.gestionar` (sólo Administrador, matriz de HU-020).
- **Reglas**: documento único; Jurídica ⇒ NIT con dígito de verificación y "Es agencia"
  disponible (Natural no puede ser agencia); porcentajes 0–100 con dos decimales; sede obligatoria;
  porcentaje por año (`pct_para_anio`) para HU-018 y HU-016.
- **Vendedor de la póliza**: `Poliza.vendedor` (FK). El paso 4 del asistente (HU-014) elige entre
  los vendedores **activos** (RN-2): el Administrador cualquiera; el Asesor comercial sólo el
  vendedor enlazado a su cuenta. `asesor` (la cuenta dueña, que decide "sus pólizas" en HU-020)
  pasa a ser la cuenta enlazada al vendedor o, si no tiene, quien emite.
- **Pantallas** `VendedoresListPage.tsx` (pestañas Activos / Inactivos, buscador por nombre o
  documento) y `VendedorFormPage.tsx` (alta y edición, tabla de porcentajes por año) conectadas al
  API.
- **Semilla**: vendedores del prototipo anonimizados, dos de ellos enlazados a las cuentas de Laura
  Gómez y Carlos Rincón; las pólizas de la semilla quedan con su vendedor.

## Capabilities

### New Capabilities
- `vendedores`: alta, edición, búsqueda, activación y esquema de comisión de los vendedores.

### Modified Capabilities
- `emision-polizas`: la póliza se asigna a un vendedor activo (antes, a una cuenta de usuario).

## Impact

- Nuevo: `api/apps/comisiones/` (modelos, migraciones, servicios, router, semilla, pruebas),
  `app/src/api/vendedores.ts`, `e2e/specs/hu-017-vendedores.spec.ts`.
- Modificado: `apps/polizas` (FK `vendedor`, emisión, detalle, semilla), `apps/usuarios/permisos.py`
  (`vendedores.ver`, `vendedores.gestionar`), `config/api.py`, `config/settings/base.py`,
  `core/management/commands/seed.py` (orden), `PolizaCreatePage.tsx`, `api/emision.ts`, el e2e de
  HU-014.
