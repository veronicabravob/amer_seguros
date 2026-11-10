## 1. Modelo y reglas (backend)

- [ ] 1.1 Crear `apps/catalogos` (apps.py, registro en `INSTALLED_APPS`); verificar que `manage.py check` pasa
- [ ] 1.2 Implementar `apps/catalogos/nit.py` (`normalizar_nit`, `digito_verificacion`); verificar con pruebas de formato con y sin puntos, diez dígitos, longitud inválida, letras y DV incorrecto (RN-1)
- [ ] 1.3 Crear el modelo `Aseguradora` (D1) con `validar_porcentaje` y su migración; verificar con pruebas de 0, 100, -0.01, 100.01 y tres decimales (RN-2) y `makemigrations --check`

## 2. Servicios

- [ ] 2.1 `crear_aseguradora` / `actualizar_aseguradora` con normalización del NIT, unicidad (`nit_duplicado`, 409) y bitácora; verificar con pruebas de alta, NIT duplicado escrito en otro formato, edición sin cambiar NIT y evento de bitácora (CA-1, CA-2)
- [ ] 2.2 `listar_aseguradoras(usuario, q, activa)` con búsqueda por nombre o NIT (con o sin puntos) y conteo de ramos; verificar con pruebas de texto parcial, mayúsculas, NIT sin puntos y filtro `activa` (CA-5, RN-3)
- [ ] 2.3 `cambiar_estado` con el punto de extensión `contar_polizas_vigentes`; verificar con monkeypatch que con pólizas vigentes responde `aseguradora_con_polizas_vigentes` con el número, y que sin ellas inactiva y reactiva (CA-6)

## 3. API

- [ ] 3.1 Esquemas `AseguradoraIn`, `AseguradoraOut`, `EstadoIn`; router en `config/api.py` (`/api/aseguradoras`); verificar con pruebas de contrato: 201, 200, 404, 409, 422 con `campo`, 401 sin sesión y 403 del asesor en POST/PUT/PATCH

## 4. Semilla

- [ ] 4.1 `apps/catalogos/seed.py` con `sembrar`/`limpiar` de las diez aseguradoras del prototipo; verificar que dos corridas no duplican y que `--limpiar` las repone

## 5. Frontend

- [ ] 5.1 `app/src/api/aseguradoras.ts` y `erroresPorCampo`; verificar con pruebas de Vitest (rutas, cuerpo, query y traducción de 409/422 a errores por campo)
- [ ] 5.2 Conectar `AseguradorasListPage.tsx` (búsqueda, pestañas con conteo, paginación local, editar) con los `data-testid` de D9
- [ ] 5.3 Conectar `AseguradoraFormPage.tsx` (alta y edición por `?id=`, obligatorios en el cliente, errores por campo, activar/inactivar); verificar con pruebas de Vitest que sin nombre o NIT no se llama al API (CA-3)
- [ ] 5.4 Añadir `.hint.err` / `.inp.err` a `global.css` sólo con tokens

## 6. Pruebas y cierre

- [ ] 6.1 `e2e/specs/hu-004-aseguradoras.spec.ts` con un `test()` por cada `#### Scenario`
- [ ] 6.2 Gate: `ruff`, `makemigrations --check`, `pytest --cov=apps` (≥ 80 % en `apps/catalogos`), `npm run lint`, `tsc -b`, `test:unit`, `build` y la suite E2E completa
- [ ] 6.3 `openspec validate hu-004-aseguradoras` y archivo del cambio
