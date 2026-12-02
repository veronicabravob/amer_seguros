## 1. Backend

- [ ] 1.1 `Usuario.Rol.TECNICO` y migración `0006_rol_tecnico` (opciones + Recepción → Técnico, reversible) (D1); verificar con pytest
- [ ] 1.2 Nueva matriz, `afiliacion.*` y `ACCIONES_CONFIGURACION` (D2, D3); pytest de la matriz por perfil
- [ ] 1.3 Tipos de afiliación con `afiliacion.*` en `/api/parametros` (D3)
- [ ] 1.4 Ramos: conservar comisiones sin `comisiones.ver` (D5); pytest
- [ ] 1.5 Vendedores: esquema de comisión oculto y conservado sin `comisiones.ver` (D5); pytest
- [ ] 1.6 Vendedores asignables por alcance de `polizas.editar` (D6); pytest
- [ ] 1.7 Semilla: Paula Ruiz Técnico (inactiva) y cuenta Técnico activa (D7)
- [ ] 1.8 Ajustar pytest existentes a la nueva matriz; pruebas de endpoints permitidos/denegados por perfil

## 2. Frontend

- [ ] 2.1 Perfiles (`Técnico`) y acciones nuevas en `api/usuarios.ts` y `api/sesion.ts`
- [ ] 2.2 Panel de Configuración por tarjetas y guardas por ruta (D4); vitest
- [ ] 2.3 Formularios de ramo y vendedor y listado de vendedores sin comisiones (D5); vitest
- [ ] 2.4 Ajustar vitest existentes (perfil Técnico, asesor sin crear)

## 3. Cierre

- [ ] 3.1 E2E `hu-049-perfil-tecnico.spec.ts` y specs existentes ajustadas (asesor → Técnico donde operaba)
- [ ] 3.2 Docs: HU-049, HU-020, HU-045, HU-019, DATOS.md y briefs
- [ ] 3.3 Gate (ruff, makemigrations, pytest, vitest, tsc, oxlint, openspec validate, e2e)
- [ ] 3.4 Archivar el cambio y fusionar las specs
