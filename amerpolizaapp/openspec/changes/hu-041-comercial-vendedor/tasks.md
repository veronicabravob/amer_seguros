## 1. Backend

- [ ] 1.1 `apps/comisiones/vendedores.py`: `enlazar_cuenta` (enlazar, crear, quitar) y filtro `sin_cuenta` en el listado (D1–D4); verificar con pytest
- [ ] 1.2 `apps/usuarios`: campos `vendedor_*` en la entrada, vendedor y `sin_vendedor` en la salida, enlace en crear y editar dentro de la transacción (D1, D6); verificar con pytest de servicio y de contrato

## 2. Frontend

- [ ] 2.1 `api/usuarios.ts` y `api/vendedores.ts`: tipos, cuerpo y validación de la sección Vendedor; verificar con vitest
- [ ] 2.2 `UsuarioFormPage`: sección Vendedor (enlazar, crear, dejar, quitar; vendedor actual con enlace) (D5); verificar con vitest
- [ ] 2.3 `UsuariosListPage` («Sin vendedor») y `VendedoresListPage` (columna Cuenta); verificar con vitest
- [ ] 2.4 `PolizaCreatePage`, sólo el bloque del vendedor del paso 4 (D7); verificar con vitest

## 3. E2E y cierre

- [ ] 3.1 `e2e/specs/hu-041-comercial-vendedor.spec.ts`: un `test()` por escenario
- [ ] 3.2 `docs/hu/HU-041-comercial-vendedor.md`
- [ ] 3.3 Gate (ruff, makemigrations, pytest, tsc, oxlint, vitest, e2e de la HU y afectadas, openspec validate)
- [ ] 3.4 Archivar el cambio y fusionar las specs
