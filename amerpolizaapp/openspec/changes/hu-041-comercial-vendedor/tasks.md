## 1. Backend

- [x] 1.1 `apps/comisiones/vendedores.py`: `asegurar_vendedor` (enlazar o crear por documento), `sincronizar_con_cuenta` y filtro `sin_cuenta` (D1–D4); verificar con pytest
- [x] 1.2 `apps/usuarios`: documento del vendedor en la entrada; vendedor, `sin_vendedor` y `vendedor_creado` en la salida; vendedor al crear y editar dentro de la transacción (D3, D5, D7); verificar con pytest de servicio y de contrato
- [x] 1.3 `enlace_cuentas.py` y comando `enlazar_vendedores` (D6); verificar con pytest

## 2. Frontend

- [x] 2.1 `api/usuarios.ts`: tipos, cuerpo y validación del documento; verificar con vitest
- [x] 2.2 `UsuarioFormPage`: sección Vendedor (documento, vendedor enlazado con enlace, cambiar); verificar con vitest
- [x] 2.3 `UsuariosListPage` («Sin vendedor» y aviso de vendedor creado) y `VendedoresListPage` (columna Cuenta); verificar con vitest
- [x] 2.4 `PolizaCreatePage`, sólo el bloque del vendedor del paso 4 (D8); verificar con vitest

## 3. E2E y cierre

- [ ] 3.1 `e2e/specs/hu-041-comercial-vendedor.spec.ts`: un `test()` por escenario visible (los del comando, con pytest) y ajuste de `hu-019-usuarios.spec.ts`
- [ ] 3.2 `docs/hu/HU-041-comercial-vendedor.md`
- [ ] 3.3 Gate (ruff, makemigrations, pytest, tsc, oxlint, vitest, e2e de la HU y afectadas, openspec validate)
- [ ] 3.4 Archivar el cambio y fusionar las specs
