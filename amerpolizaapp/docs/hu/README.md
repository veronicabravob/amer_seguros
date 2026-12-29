# Historias de usuario — AMER Pólizas

Este catálogo se derivó por ingeniería inversa del prototipo React que vive en `app/`.
Cada HU describe **comportamiento observable**, no implementación, para que pueda
convertirse casi literalmente en una especificación de OpenSpec (`### Requirement` +
`#### Scenario`) y en un caso de prueba funcional de Playwright.

## Cómo leer una HU

| Sección | Para qué sirve |
|---|---|
| Historia | El valor: rol, capacidad, beneficio |
| Contexto en el prototipo | Dónde se ve hoy en `app/` (pantalla y ruta) |
| Criterios de aceptación | **CUANDO / ENTONCES** — cada uno es un `#### Scenario` y una prueba E2E |
| Reglas de negocio | Restricciones que van al backend y a las pruebas unitarias |
| Datos y API | Campos y endpoints propuestos para Django Ninja |
| Hecho cuando | Definition of Done de la HU |

## Convención de identificadores

`HU-###` es estable: se cita en el commit, en la rama, en el nombre del cambio de
OpenSpec (`openspec/changes/hu-###-<slug>/`) y en el `test.describe()` de Playwright.

## Índice

### E0 — Fundación técnica y acceso
- [HU-001 — Autenticación de usuario](HU-001-autenticacion.md)
- [HU-002 — Estructura de navegación de la aplicación](HU-002-navegacion.md)
- [HU-003 — Búsqueda global](HU-003-busqueda-global.md)

### E1 — Catálogos maestros
- [HU-004 — Gestionar aseguradoras](HU-004-aseguradoras.md)
- [HU-005 — Gestionar ramos y subramos](HU-005-ramos.md)
- [HU-006 — Catálogos simples de configuración](HU-006-catalogos-simples.md)
- [HU-007 — Gestionar sedes](HU-007-sedes.md)

### E2 — Clientes
- [HU-008 — Listar y filtrar clientes](HU-008-listar-clientes.md)
- [HU-009 — Crear cliente](HU-009-crear-cliente.md)
- [HU-010 — Ver detalle de cliente](HU-010-detalle-cliente.md)
- [HU-011 — Editar cliente y cambiar su estado](HU-011-editar-cliente.md)
- [HU-040 — Clientes duplicados en la importación y unificación](HU-040-clientes-duplicados-importacion.md)

### E3 — Pólizas
- [HU-012 — Listar pólizas con filtros y vistas](HU-012-listar-polizas.md)
- [HU-013 — Ver detalle de póliza](HU-013-detalle-poliza.md)
- [HU-014 — Crear póliza (asistente de 4 pasos)](HU-014-crear-poliza.md)
- [HU-015 — Cálculo de prima, IVA y comisión](HU-015-calculo-prima.md)
- [HU-016 — Renovar póliza](HU-016-renovar-poliza.md)

### E4 — Vendedores y comisiones
- [HU-017 — Gestionar vendedores](HU-017-vendedores.md)
- [HU-018 — Comisión liquidada por póliza](HU-018-comision-poliza.md)

### E5 — Usuarios y permisos
- [HU-019 — Gestionar usuarios de la agencia](HU-019-usuarios.md)
- [HU-020 — Control de acceso por rol](HU-020-roles-permisos.md)

### E6 — Tablero y alertas
- [HU-021 — Indicadores del tablero](HU-021-kpis.md)
- [HU-022 — Bandeja "Requiere tu atención"](HU-022-requiere-atencion.md)
- [HU-023 — Producción mensual y cartera por ramo](HU-023-produccion-cartera.md)
- [HU-038 — Tablero renovado](HU-038-tablero-renovado.md) *(reemplaza la bandeja de HU-022 y los bloques de HU-021 y HU-023)*

### E7 — Operación masiva y comunicaciones
- [HU-024 — Selección múltiple y acciones masivas](HU-024-acciones-masivas.md)
- [HU-025 — Exportar listados](HU-025-exportar.md)
- [HU-026 — Notificaciones automáticas al cliente](HU-026-notificaciones.md)

### E8 — Expediente de la póliza
- [HU-027 — Anexos de póliza](HU-027-anexos.md)
- [HU-028 — Archivos adjuntos](HU-028-archivos.md)
- [HU-029 — Bitácora de cobro](HU-029-bitacora-cobro.md)
- [HU-030 — Siniestros e historial de la póliza](HU-030-siniestros-historial.md)
- [HU-031 — Archivos del cliente](HU-031-archivos-cliente.md)
- [HU-032 — Documentos obligatorios por ramo principal](HU-032-documentos-obligatorios.md)

### E10 — Cobros
- [HU-033 — Cuotas y cartera de la póliza](HU-033-cuotas-cartera.md)
- [HU-034 — Recibos de caja y cuadre de caja](HU-034-recibos-cuadre-caja.md)
- [HU-035 — Por pagar a aseguradoras](HU-035-por-pagar-aseguradoras.md)
- [HU-036 — Comisiones por cobrar a las aseguradoras](HU-036-comisiones-por-cobrar.md)
- [HU-037 — Liquidación de vendedores configurable](HU-037-liquidacion-vendedores-configurable.md) *(pendiente)*
- [HU-039 — Importar la cartera por cobrar del sistema anterior](HU-039-importar-cartera.md)

### E11 — Ajustes pedidos por AMER (30-nov)
- [HU-041 — La cuenta del comercial queda enlazada a un vendedor](HU-041-comercial-vendedor.md)
- [HU-042 — Exportar por rango de fechas con primas sin IVA y ramo principal](HU-042-exportar-por-fechas.md)
- [HU-043 — Representante legal de la empresa](HU-043-representante-legal.md)
- [HU-044 — Emisión: contrato, número único, cliente nuevo y observaciones](HU-044-emision-mejoras.md)
- [HU-045 — Cancelar y reactivar una póliza](HU-045-cancelar-poliza.md)
- HU-046 — Estabilidad del backend *(rama `fix/HU-046-estabilidad-backend`, en revisión)*
- [HU-047 — Filtros múltiples iguales en toda la aplicación](HU-047-filtros-multiples.md)
- [HU-048 — Validación de campos y límites de entrada](HU-048-validacion-campos.md)

### E12 — Ajustes pedidos por AMER (02-dic)
- [HU-049 — Perfil Técnico y nueva matriz de permisos](HU-049-perfil-tecnico.md)
- [HU-051 — Fecha de expedición obligatoria al crear y renovar la póliza](HU-051-fecha-expedicion-obligatoria.md)
- [HU-052 — Documentos adicionales con nombre](HU-052-documentos-adicionales-con-nombre.md)
- [HU-053 — Siniestros: número de radicado y observación de la gestión](HU-053-siniestros-radicado-observacion.md)
- [HU-054 — La prima del anexo es un valor adicional y cuenta en la producción del mes](HU-054-anexo-prima-adicional.md)
- [HU-055 — Ramo principal y subramo en columnas separadas en la exportación](HU-055-ramo-subramo-exportacion.md)
- [HU-056 — Editar una póliza emitida](HU-056-editar-poliza.md) *(06-dic)*
- [HU-057 — La cédula del cliente se pide una sola vez](HU-057-cedula-una-vez.md) *(06-dic)*
- [HU-058 — El pago completo deja la póliza Pagada](HU-058-pago-completo-al-peso.md) *(11-dic)*

### E13 — Cartera y seguimiento (06 y 07-dic) · *pendiente de confirmación de AMER*

- [HU-059 — Plan de pago: contado o financiado en cuotas con día fijo](HU-059-plan-de-financiacion.md)
- [HU-060 — Cuotas por vencer y recordatorio de pago con valor y link](HU-060-recordatorio-de-cobro.md)
- [HU-061 — Fecha de cierre (adjudicación) en seriedad de la oferta](HU-061-fecha-de-cierre-seriedad.md)
- [HU-062 — Fecha de vencimiento del SOAT en pólizas de autos](HU-062-vencimiento-soat.md)
- [HU-063 — Buscar pólizas por placa](HU-063-buscar-por-placa.md) *(29-dic)*
- [HU-064 — Estados con nombre claro y estado «No renovable»](HU-064-estados-claros-y-no-renovable.md) *(parte A hecha; parte B por confirmar)*

> **Nota sobre datos.** Los datos de `app/src/data/mockData.ts` fueron anonimizados:
> documentos, cédulas, NIT de clientes, teléfonos, correos, direcciones de sedes y
> nombres de personas naturales son ficticios. Ver `docs/DATOS.md`.
