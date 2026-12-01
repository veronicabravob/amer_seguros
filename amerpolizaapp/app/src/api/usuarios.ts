/** Llamadas de la gestión de cuentas del equipo (HU-019). */

import { enConsulta, todos, type Seleccion } from '../components/filtros/seleccion';
import { pedir } from './client';

/** Los cuatro perfiles fijos (RN-1). El texto es el valor que viaja al API. */
export const PERFILES = ['Administrador', 'Asesor comercial', 'Cobros', 'Recepción'] as const;
export type Perfil = (typeof PERFILES)[number];

/** Una cuenta tal como la devuelve el API: nunca trae la contraseña. */
export type UsuarioApi = {
  id: number;
  nombre: string;
  correo: string;
  nombre_usuario: string;
  telefono: string;
  rol: Perfil;
  sede_id: number | null;
  /** Nombre de la sede (texto), calculado por el API. */
  sede: string;
  estado: 'Activo' | 'Inactivo';
  activo: boolean;
  iniciales: string;
  creado_en: string;
};

/** Lo que captura el formulario. `sede_id` es texto porque sale de un `<select>`. */
export type UsuarioFormulario = {
  nombre: string;
  correo: string;
  nombre_usuario: string;
  telefono: string;
  rol: Perfil | '';
  sede_id: string;
  password: string;
  password_confirmacion: string;
};

export const USUARIO_VACIO: UsuarioFormulario = {
  nombre: '',
  correo: '',
  nombre_usuario: '',
  telefono: '',
  rol: '',
  sede_id: '',
  password: '',
  password_confirmacion: '',
};

export const MENSAJE_OBLIGATORIO = 'Este campo es obligatorio';
export const MENSAJE_CONFIRMACION = 'La confirmación no coincide con la contraseña';

/** Precarga el formulario de edición; la contraseña queda vacía (se conserva si no se toca). */
export function formularioDe(usuario: UsuarioApi): UsuarioFormulario {
  return {
    nombre: usuario.nombre,
    correo: usuario.correo,
    nombre_usuario: usuario.nombre_usuario,
    telefono: usuario.telefono,
    rol: usuario.rol,
    sede_id: usuario.sede_id === null ? '' : String(usuario.sede_id),
    password: '',
    password_confirmacion: '',
  };
}

/**
 * Validación previa al envío: obligatorios y confirmación de contraseña (CA-2). La política de
 * contraseña y la unicidad las decide el API.
 */
export function validarUsuario(
  valores: UsuarioFormulario,
  { creando }: { creando: boolean },
): Record<string, string> {
  const errores: Record<string, string> = {};
  const obligatorios: (keyof UsuarioFormulario)[] = [
    'nombre',
    'correo',
    'nombre_usuario',
    'rol',
    'sede_id',
  ];
  if (creando) obligatorios.push('password');
  for (const campo of obligatorios) {
    if (valores[campo].trim() === '') errores[campo] = MENSAJE_OBLIGATORIO;
  }
  const hayPassword = valores.password !== '' || valores.password_confirmacion !== '';
  if (hayPassword && valores.password !== valores.password_confirmacion) {
    errores.password_confirmacion = MENSAJE_CONFIRMACION;
  }
  return errores;
}

/** Cuerpo para el API: la contraseña sólo viaja si se escribió. */
export function cuerpoDe(valores: UsuarioFormulario) {
  return {
    nombre: valores.nombre.trim(),
    correo: valores.correo.trim(),
    nombre_usuario: valores.nombre_usuario.trim(),
    telefono: valores.telefono.trim(),
    rol: valores.rol,
    sede_id: Number(valores.sede_id),
    password: valores.password === '' ? null : valores.password,
    password_confirmacion:
      valores.password === '' && valores.password_confirmacion === ''
        ? null
        : valores.password_confirmacion,
  };
}

/** HU-047: uno o varios perfiles, o todos menos (`rol_excluir`). */
export function listarUsuarios(
  filtros: { q?: string; rol?: Seleccion<Perfil> } = {},
  signal?: AbortSignal,
): Promise<UsuarioApi[]> {
  const q = filtros.q?.trim();
  return pedir<UsuarioApi[]>('/usuarios', {
    query: { q: q === '' ? undefined : q, ...enConsulta('rol', filtros.rol ?? todos()) },
    signal,
  });
}

export function obtenerUsuario(id: number, signal?: AbortSignal): Promise<UsuarioApi> {
  return pedir<UsuarioApi>(`/usuarios/${id}`, { signal });
}

export function crearUsuario(valores: UsuarioFormulario, activo: boolean): Promise<UsuarioApi> {
  return pedir<UsuarioApi>('/usuarios', {
    metodo: 'POST',
    cuerpo: { ...cuerpoDe(valores), activo },
  });
}

export function editarUsuario(id: number, valores: UsuarioFormulario): Promise<UsuarioApi> {
  return pedir<UsuarioApi>(`/usuarios/${id}`, { metodo: 'PUT', cuerpo: cuerpoDe(valores) });
}

export function cambiarEstadoUsuario(id: number, activo: boolean): Promise<UsuarioApi> {
  return pedir<UsuarioApi>(`/usuarios/${id}/estado`, { metodo: 'PATCH', cuerpo: { activo } });
}
