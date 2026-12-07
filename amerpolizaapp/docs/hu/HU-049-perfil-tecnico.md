# HU-049 — Perfil Técnico y nueva matriz de permisos

|  |  |
|---|---|
| **Épica** | E12 — Ajustes pedidos por AMER (02-dic) |
| **Prioridad** | Must |
| **Depende de** | HU-002 (navegación), HU-019 (usuarios), HU-020 (permisos), HU-034 (caja), HU-041 (comercial y vendedor), HU-045 (cancelar póliza) |
| **Tipo** | Cambio de reglas de acceso (perfiles y matriz) |

## Historia

**Como** administradora de la agencia
**quiero** que cada perfil tenga exactamente los permisos de la matriz que definimos, con el perfil
Técnico en lugar de Recepción
**para** que el asesor comercial sólo consulte, Cobros y el Técnico operen pólizas y clientes, y el
Técnico mantenga los catálogos de pólizas y los vendedores.

## Pedido textual de AMER (02-dic)

Hoja «Perfiles y permisos AMER»: una matriz por módulo (consultar, crear, editar, anular, cuadrar,
etc.) con las columnas Administrador, Asesor comercial, Cobros y «TECNICO» (en la columna que antes
era Recepción). Documento de comentarios: «El perfil técnico maneja los catálogos de pólizas en
configuración: aseguradoras, ramos, ramos principales, coberturas, motivos de estado de póliza y
estados de siniestros, y la creación de vendedores».

## Contexto

La matriz de HU-020 (`api/apps/usuarios/permisos.py`) es la única fuente de verdad: el backend la
valida en cada endpoint (`requiere_permiso`) y la SPA la recibe ya resuelta en `GET /api/auth/me`
(`permisos` para el menú, `acciones` para botones y rutas). HU-045 dejó pendiente el «perfil
técnico», que AMER ahora define: es el antiguo perfil Recepción con más alcance.

## Matriz resultante

| Acción | Administrador | Asesor comercial | Cobros | Técnico |
|---|---|---|---|---|
| `dashboard.ver` | Todas | Propias (su cartera) | Todas | Todas |
| `clientes.ver` | Sí | Sí | Sí | Sí |
| `clientes.crear` / `clientes.editar` | Sí | **No** | **Sí** | Sí / **Sí** |
| `polizas.ver` | Sí | Sí | Sí | Sí |
| `polizas.crear` / `polizas.editar` | Sí / Todas | **No** | **Sí / Todas** | **Sí / Todas** |
| `polizas.cancelar` (y reactivar) | Sí | No | **Sí** | **Sí** |
| `notificaciones.enviar` | Sí | Sí | No | **Sí** |
| `notificaciones.procesar` | Sí | No | No | No |
| `cobros.ver` | Sí | Sí (lectura) | Sí | **Sí** |
| `cobros.registrar` | Sí | No | Sí | **Sí** |
| `caja.cuadrar` | Sí | No | Sí | No |
| `caja.anular` | Sí | No | **Sí** | No |
| `giros.registrar` | Sí | No | Sí | No |
| `giros.anular` | Sí | No | No | No |
| `comisiones.ver` / `.cobrar` / `.anular` | Sí | No | No | No |
| `vendedores.ver` / `vendedores.gestionar` | Sí | No | **Sí** | **Sí** |
| `usuarios.ver` / `usuarios.gestionar` | Sí | No | No | No |
| `sedes.gestionar` | Sí | No | No | No |
| `aseguradoras.gestionar`, `ramos.gestionar`, `parametros.gestionar` | Sí | No | No | **Sí** |
| `afiliacion.gestionar` (nueva) | Sí | No | No | No |
| `aseguradoras.ver`, `ramos.ver`, `sedes.ver`, `parametros.ver`, `afiliacion.ver` | Sí | Sí (desviación, RN-4) | Sí | Sí |
| `configuracion.ver` | Sí | No | **Sí** | **Sí** |

En negrilla, lo que cambia respecto a HU-020/HU-045.

## Criterios de aceptación

### CA-1 — Recepción pasa a llamarse Técnico
**CUANDO** se aplica la actualización
**ENTONCES** las cuentas con perfil Recepción quedan con perfil Técnico (migración de datos), y el
perfil se llama «Técnico» en el formulario y en el filtro de Configuración › Usuarios, en la
semilla y en `GET /api/auth/me`. Un perfil desconocido (p. ej. un «Recepción» que quedara en la
base) no tiene ningún permiso.

### CA-2 — El asesor comercial sólo consulta
**CUANDO** ingresa un asesor comercial
**ENTONCES** ve Inicio (sólo su cartera), Clientes, Pólizas y Cobros (lectura), no ve «Nuevo
cliente», «Crear póliza», «Editar», «Renovar» ni las acciones del expediente (anexos, archivos,
siniestros); puede enviar avisos de vencimiento; y el API le responde `403` si intenta crear o
editar clientes o pólizas.

### CA-3 — Cobros opera pólizas y clientes
**CUANDO** ingresa un usuario de Cobros
**ENTONCES** puede crear y editar clientes y pólizas (de cualquier asesor), cancelar y reactivar
pólizas, registrar pagos, cuadrar la caja y **anular recibos**, girar a las aseguradoras (sin anular
giros) y gestionar vendedores; no envía avisos ni ve comisiones, usuarios ni sedes.

### CA-4 — El Técnico opera pólizas, clientes y catálogos de pólizas
**CUANDO** ingresa un usuario Técnico
**ENTONCES** puede crear y editar clientes y pólizas, cancelar y reactivar pólizas, enviar avisos,
registrar pagos (sin caja ni giros), gestionar vendedores y los catálogos de pólizas (Aseguradoras,
Ramos, Ramos principales, Coberturas, Motivos de estado de póliza y Estados de siniestros); no ve
comisiones, usuarios, sedes ni tipos de afiliación.

### CA-5 — Configuración muestra sólo lo que el perfil puede usar
**CUANDO** un perfil abre Configuración
**ENTONCES** la sección aparece en el menú si puede gestionar al menos una tarjeta, y el panel
muestra sólo esas tarjetas: el Administrador todas; el Técnico las seis de «Catálogos de pólizas» y
Vendedores; Cobros sólo Vendedores. Un grupo sin tarjetas no aparece.

### CA-6 — Acceso directo a una tarjeta sin permiso
**CUANDO** un perfil abre por URL una pantalla de Configuración que no puede usar (p. ej. el Técnico
`/configuracion/usuarios` o `/configuracion/sedes`) o llama a su endpoint
**ENTONCES** la interfaz muestra «No tienes permiso para esta sección» y el API responde `403`
(auditado).

### CA-7 — Comisiones en los formularios de configuración
**CUANDO** un perfil sin `comisiones.ver` (Técnico, Cobros) crea o edita un ramo o un vendedor
**ENTONCES** el formulario no muestra los porcentajes de comisión (ni gastos por defecto del ramo, ni
el esquema de comisión del vendedor), el API no los entrega, y al guardar se conservan los valores
existentes; en un registro nuevo quedan en 0 % hasta que el Administrador los configure.

### CA-8 — Emisión por Cobros y el Técnico
**CUANDO** Cobros o el Técnico emiten o renuevan una póliza
**ENTONCES** el paso del vendedor les ofrece todos los vendedores activos (como al Administrador),
porque su alcance sobre pólizas es «Todas».

## Reglas de negocio

- RN-1 — La matriz sigue siendo la única fuente de verdad; ocultar algo en la interfaz no es control
  de acceso (HU-020 RN-1).
- RN-2 — `configuracion.ver` la tiene quien gestiona al menos una tarjeta de Configuración
  (usuarios, sedes, vendedores, comisiones, afiliación, aseguradoras, ramos o parámetros). Una
  prueba unitaria lo comprueba contra la matriz.
- RN-3 — Los valores de comisión siguen siendo sólo para `comisiones.ver` (HU-020 RN-2), también en
  los formularios de Configuración (CA-7).
- RN-4 — **Desviación deliberada**: la hoja dice que el asesor no consulta aseguradoras, ramos,
  sedes ni catálogos «para usarlos». Se le conserva la **lectura** (`*.ver`) porque las pantallas que
  sí ve la necesitan (filtros de listados, nombres en el detalle de la póliza, tipos de afiliación
  en la ficha del cliente). No tiene ninguna acción de gestión ni ve Configuración.
- RN-5 — HU-041 sigue igual: al crear la cuenta de un asesor comercial se crea o enlaza su vendedor.
- RN-6 — `polizas.cancelar` (cancelar y reactivar, HU-045) pasa a Administrador, Cobros y Técnico.
- RN-7 — `afiliacion.ver`/`afiliacion.gestionar` (nuevas) separan los tipos de afiliación de los
  catálogos de pólizas (`parametros.*`), porque AMER no se los asignó al Técnico.

## Datos y API

| Método | Ruta | Cambio |
|---|---|---|
| GET | `/api/auth/me` | `rol: "Técnico"`; `acciones` y `permisos` de la nueva matriz |
| GET/POST/PUT/PATCH/DELETE | `/api/parametros/tipos-afiliacion` | Ahora `afiliacion.ver` / `afiliacion.gestionar` |
| GET/PUT | `/api/ramos/{id}` | Sin `comisiones.ver`, `pct` y `gastos_defecto` en `null`; al guardar se conservan |
| GET/POST/PUT | `/api/vendedores` | Sin `comisiones.ver`, el esquema de comisión en `null`; al guardar se conserva |
| GET | `/api/polizas/vendedores` | Todos los activos para perfiles con `polizas.editar` Todas |

Migración: `usuarios/0006_rol_tecnico` (cambia las opciones del campo `rol` y pasa «Recepción» →
«Técnico»; reversible).

## Preguntas abiertas para AMER

1. ¿El Técnico y Cobros deben ver y editar los porcentajes de comisión en los formularios de ramos y
   vendedores? Hoy no (CA-7): los configura el Administrador; un ramo o vendedor nuevo queda en 0 %.
2. ¿El asesor comercial debe perder también la lectura de aseguradoras, ramos, sedes y catálogos?
   Hoy la conserva (RN-4) porque los filtros y el detalle la usan.
3. ¿Cobros debe ver Configuración sólo por Vendedores, o los vendedores deberían gestionarse desde
   otro lugar para él?
4. ¿El Técnico debe gestionar también los tipos de afiliación (hoy sólo el Administrador, RN-7)?

## Hecho cuando

- [x] Unitarias: matriz por perfil, `configuracion.ver` derivada, migración del rol, endpoints
  permitidos y denegados por perfil, comisiones ocultas y conservadas en ramos y vendedores.
- [x] Vitest: tarjetas del panel de Configuración por perfil, rutas de Configuración, formularios de
  ramo y vendedor sin comisiones.
- [x] E2E `e2e/specs/hu-049-perfil-tecnico.spec.ts` (Técnico gestiona un catálogo y crea un
  vendedor, no ve Usuarios ni Sedes; el asesor no ve «Crear póliza» ni «Nuevo cliente») y specs
  existentes ajustadas a la nueva matriz.
