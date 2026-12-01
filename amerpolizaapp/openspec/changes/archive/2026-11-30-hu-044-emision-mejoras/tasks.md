## 1. Contrato

- [x] 1.1 Tipo `contrato` en `TipoDocumentoPoliza`, `DOCUMENTOS_EXIGIBLES`, esquema de ramos principales y artículo del mensaje; `documento_contrato` en los multipart de emisión y renovación; palabra «contrato» en la importación (D1); verificar con pytest
- [x] 1.2 Frontend: tipo Contrato en `api/documentos.ts` (Archivos y Ramos principales) y sección «Documentos adicionales» con el contrato opcional en el paso 4; verificar con vitest

## 2. Número único global

- [x] 2.1 `emision.poliza_con_numero`, `validar_numero` sin aseguradora con la póliza existente y `409 numero_duplicado` con el mensaje nuevo (D2); verificar con pytest, incluida la renovación
- [x] 2.2 Asistente: consulta con debounce, aviso con enlace a la póliza y bloqueo del paso 1; verificar con vitest

## 3. Cliente desde el asistente

- [x] 3.1 `ClienteRapidoDialogo` con mínimos, aviso de duplicados y «Usar este cliente»; botón «Crear cliente» con `clientes.crear` (D3); verificar con vitest

## 4. Observaciones

- [x] 4.1 Campo `observaciones` (migración 0014), emisión, detalle y `PATCH /{id}/observaciones` con bitácora (D4); verificar con pytest
- [x] 4.2 Paso 2, resumen y tarjeta editable en el detalle; verificar con vitest

## 5. Cierre

- [x] 5.1 E2E `hu-044-emision-mejoras.spec.ts` (un test por escenario) y specs de emisión afectadas
- [x] 5.2 `docs/hu/HU-044-emision-mejoras.md`
- [x] 5.3 Gate (ruff, makemigrations, pytest, vitest, typecheck, oxlint, openspec validate)
- [x] 5.4 Archivar el cambio y fusionar las specs
