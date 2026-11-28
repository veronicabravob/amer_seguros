# HU-005 — Gestionar ramos y subramos

|  |  |
|---|---|
| **Épica** | E1 — Catálogos maestros |
| **Prioridad** | Must |
| **Depende de** | HU-004 |

## Historia

**Como** administrador
**quiero** definir los ramos y subramos con su esquema de comisión por aseguradora
**para** que al crear una póliza el sistema sepa qué comisión y qué impuestos aplican.

## Contexto en el prototipo

`config/RamosListPage.tsx` lista nombre, aseguradora, "+N" aseguradoras adicionales, IVA y fecha.
`config/RamoFormPage.tsx` captura ramo principal (Autos/Vehículos, Cumplimiento, Responsabilidad
Civil, Vida, Salud, Transporte, Todo Riesgo, Manejo), subramo, "Calcular IVA a gastos de expedición",
"Mostrar en mapa de oportunidad" y comisiones por aseguradora.

> **Actualización (2026-11-28, cambio `hu-005-ramo-principal-catalogo`):** el ramo principal ya no
> es una lista fija. Es un catálogo configurable en **Configuración → Ramos principales**
> (nombre único, activo/inactivo y la marca "Admite beneficiario oneroso"). Las ocho líneas del
> prototipo se siembran al migrar (con beneficiario oneroso en Autos/Vehículos y Cumplimiento) y la
> importación desde Excel trae las líneas reales del sistema anterior una a una.

## Criterios de aceptación

### CA-1 — Crear ramo con subramo
**CUANDO** el administrador selecciona un ramo principal, escribe un subramo y guarda
**ENTONCES** el ramo aparece en el listado con la fecha de creación del día.

### CA-2 — Comisión por aseguradora
**CUANDO** asocia dos aseguradoras al mismo ramo con porcentajes de comisión distintos
**ENTONCES** el listado muestra la aseguradora principal y el indicador "+1", y cada porcentaje queda disponible para el cálculo de la póliza.

### CA-3 — Combinación única
**CUANDO** intenta crear un ramo con la misma combinación ramo principal + subramo
**ENTONCES** el sistema rechaza el guardado indicando que ya existe.

### CA-4 — IVA sobre gastos
**CUANDO** activa "Calcular IVA a gastos de expedición"
**ENTONCES** las pólizas nuevas de ese ramo incluyen el IVA sobre los gastos en su liquidación.

### CA-5 — Búsqueda
**CUANDO** busca por nombre de ramo o de aseguradora
**ENTONCES** el listado se filtra por cualquiera de los dos campos.

## Reglas de negocio

- RN-1 — Un ramo pertenece a una línea de negocio (ramo principal) y puede tener varias aseguradoras.
  Las líneas son configurables: el formulario ofrece sólo las activas; una línea con ramos no se
  elimina, se inactiva (sus ramos siguen funcionando).
- RN-4 — La marca "Admite beneficiario oneroso" de la línea decide si las pólizas de sus ramos piden
  beneficiario oneroso (HU-013 CA-4).
- RN-2 — La comisión por aseguradora se expresa en porcentaje con dos decimales.
- RN-3 — No se puede eliminar un ramo con pólizas asociadas; sólo inactivarlo.

## Datos y API (Django Ninja)

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/ramos?q=&activo=` | Listado |
| POST | `/api/ramos` | Crear con `ramo_principal_id` y `comisiones: [{aseguradora_id, pct}]` |
| GET/PUT | `/api/ramos/{id}` | Detalle y edición (responde `ramo_principal_id` y el nombre en `ramo_principal`) |
| GET/POST | `/api/parametros/ramos-principales?q=&activo=` | Ramos principales (`ramos.ver` / `ramos.gestionar`) |
| PUT/PATCH/DELETE | `/api/parametros/ramos-principales/{id}[/estado]` | Editar, activar o inactivar, eliminar sin ramos |

## Hecho cuando

- [ ] Unitarias: unicidad ramo+subramo, resolución de la comisión aplicable por aseguradora.
- [ ] E2E `e2e/hu-005-ramos.spec.ts`: crear ramo con dos aseguradoras y verificar "+1" en el listado.
