## 1. Backend: permisos y contrato de la sesión

- [ ] 1.1 Crear `apps/usuarios/permisos.py` con las secciones y la matriz provisional rol → secciones (design D1); verificar con pruebas que Administrador recibe las cuatro, los demás roles todas menos `configuracion`, el orden es el del menú y un rol desconocido no recibe ninguna
- [ ] 1.2 Añadir `AGENCIA_NOMBRE` a `config/settings/base.py` y los campos `agencia` y `permisos` a `UsuarioOut` (design D2, D3); verificar con pruebas que `GET /api/auth/me` y `POST /api/auth/login` los devuelven para Administrador y Asesor comercial, y que el nombre sale del setting

## 2. Frontend: menú y acceso por permisos

- [ ] 2.1 Ampliar `UsuarioSesion` en `app/src/api/sesion.ts` con `agencia` y `permisos`; ajustar los datos de prueba existentes; verificar con `tsc -b`
- [ ] 2.2 Crear `app/src/components/layout/menu.ts` con los grupos del menú y `gruposVisibles(permisos)` (design D4); verificar con pruebas unitarias por rol (todas, sin Configuración, sin permisos, sección desconocida)
- [ ] 2.3 Armar `Sidebar` con `gruposVisibles` y `data-testid` por ítem; verificar con pruebas que el ítem activo se marca en rutas hijas y que el grupo Sistema desaparece sin `configuracion`
- [ ] 2.4 Mostrar la agencia en `Topbar` (design D6); verificar con pruebas de agencia con y sin sede
- [ ] 2.5 Crear `RutaConPermiso` y la pantalla `SinPermiso` (design D5) y envolver cada sección en `App.tsx`; verificar con pruebas que sin permiso se ve "No tienes permiso" y con permiso la pantalla

## 3. Verificación de punta a punta

- [ ] 3.1 Escribir `e2e/specs/hu-002-navegacion.spec.ts` con un `test()` por Scenario de `specs/navegacion/spec.md`
- [ ] 3.2 Gate completo: ruff, migraciones, pytest con cobertura, lint, `tsc -b`, Vitest, build y la suite E2E completa (incluida la regresión de HU-001)
