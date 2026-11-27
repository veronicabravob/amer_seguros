## Context

- `apps/usuarios` (HU-001) tiene `Usuario` con `rol` (texto con opciones fijas) y `sede` (texto
  libre). `apps/sedes` (HU-007) cuenta usuarios comparando nombres y propaga el renombre.
- La migración inicial de `sedes` depende de `usuarios.0001` (columnas de auditoría), así que la
  llave foránea de `Usuario` a `Sede` va en una migración posterior de `usuarios` que depende de
  `sedes.0001`: no hay ciclo.
- La base compartida (`guardar`, `registrar_evento`, `normalizar`/`buscar`, formato único de
  errores, `requiere_rol`) ya existe.

## Goals / Non-Goals

**Goals**
- Alta, edición, listado filtrable y activación/desactivación de cuentas desde la interfaz.
- Integridad: sede como relación, correo y nombre de usuario únicos, nunca sin administradores.

**Non-Goals**
- Qué puede hacer cada perfil (HU-020).
- Cambio de contraseña por el propio usuario, recuperación por correo, invitaciones.
- Enlace usuario ↔ vendedor (HU-017).

## Decisions

### D1 — Credencial de ingreso

Se sigue ingresando con el **correo** (HU-001). `nombre_usuario` es un identificador visible y
único (minúsculas, 3–40 caracteres `a-z 0-9 . _ -`). Decisión abierta 1 del brief.

### D2 — Contraseña inicial

La define el Administrador al crear (con confirmación). No se fuerza el cambio al primer ingreso
ni se envía por correo (fuera de alcance). El interruptor "Generar contraseña automáticamente y
enviar por correo" del prototipo se retira. En la edición la contraseña es opcional: vacía,
conserva la actual.

### D3 — Política de contraseña

`django.contrib.auth.password_validation.validate_password` con los validadores de
`AUTH_PASSWORD_VALIDATORS` (los de HU-001: longitud mínima 8 y contraseña común) más
`apps.usuarios.validadores.LetrasYNumerosValidator`. El error responde `422` con
`campo = "password"`. La confirmación distinta responde `422` con
`campo = "password_confirmacion"`. `fijar_password` del modelo sigue exigiendo sólo la longitud
(RN-1 de HU-001); la política completa se aplica en la gestión.

### D4 — `sede` como llave foránea

`Usuario.sede = ForeignKey(Sede, null=True, on_delete=PROTECT, related_name="usuarios_asignados")`.
`null=True` sólo para las cuentas creadas por `createsuperuser` o heredadas sin sede reconocible;
la API exige `sede_id` (RN-3). Migraciones:

1. `0003`: añade `sede_ref` (FK) y los campos nuevos como opcionales.
2. `0004` (datos): asigna `sede_ref` buscando la sede por nombre normalizado; deriva
   `nombre_usuario` de la parte local del correo (con sufijo numérico si choca) y
   `nombre_normalizado`.
3. `0005`: borra el texto `sede`, renombra `sede_ref` → `sede` y vuelve `nombre_usuario` único y
   obligatorio.

`GET /api/auth/me` resuelve `sede` al nombre (texto, `""` si no tiene).

### D5 — Último administrador activo

En `editar` y `cambiar_estado`, dentro de una transacción con `select_for_update` sobre los
administradores activos: si la cuenta es el único Administrador activo, no puede quedar inactiva
ni cambiar a otro perfil → `409 ultimo_administrador`.

### D6 — Desactivación

Pone `estado = Inactivo` y revoca sus sesiones vivas; no borra nada (sus registros siguen
atribuidos por `creado_por`/`actualizado_por` y la bitácora). El ingreso posterior responde 403
"Tu cuenta está inactiva…" (HU-001).

### D7 — Bitácora

Crear, editar y cambiar estado dejan evento en `Bitacora` (`usuarios.Usuario`). Los datos del
evento nunca incluyen la contraseña ni su hash.

### D8 — Búsqueda y filtro

`GET /api/usuarios?q=&rol=&estado=`: `q` busca en nombre (sin acentos, columna
`nombre_normalizado`), correo y nombre de usuario; `rol` filtra por perfil exacto. La pantalla
filtra por perfil en el servidor.

### D9 — Formulario

Se conservan las tres secciones del prototipo (Datos principales, Perfil y acceso,
Autenticación). El nombre se captura en un único campo "Nombre completo" (nombres y apellidos)
que se guarda tal cual en `nombre`: separar "Nombres" y "Apellidos" obligaba a partir el nombre
al editar sin una regla fiable. Género, fecha de nacimiento, "autoriza
tratamiento de datos" y "Guardar borrador" se retiran porque no forman parte de la HU.

La edición reutiliza la ruta del alta, `/configuracion/usuarios/nuevo?id=N` (el mismo patrón de
aseguradoras y ramos), así que `App.tsx` no cambia.

## Risks / Trade-offs

- [`sede` nula en cuentas heredadas] → la migración asigna por nombre; las que no coinciden quedan
  sin sede y el Administrador las corrige editándolas (la edición exige sede).
- [Cambio de forma de `Usuario`] → HU-001 y HU-002 sólo usan `sede` vía `/me`, que conserva el
  texto.
