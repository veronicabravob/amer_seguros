/** Llamadas de la gestión de cuentas del equipo (HU-019). */

import { enConsulta, todos, type Seleccion } from '../components/filtros/seleccion';
import { pedir } from './client';

/** Los cuatro perfiles fijos (RN-1). El texto es el valor que viaja al API. HU-049: Recepción
 * pasó a llamarse Técnico. */
export const PERFILES = ['Administrador', 'Asesor comercial', 'Cobros', 'Técnico'] as const;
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
  /** HU-041: vendedor enlazado a la cuenta (el del Asesor comercial). */
  vendedor_id: number | null;
  vendedor: string | null;
  vendedor_activo: boolean | null;
  /** Asesor comercial sin vendedor activo: no puede emitir pólizas. */
  sin_vendedor: boolean;
  /** En la operación que devolvió la cuenta se creó su vendedor (comisión en 0 %). */
  vendedor_creado: boolean;
};

/** HU-041: el vendedor de una cuenta es persona natural (sin NIT). */
export const TIPOS_DOCUMENTO_VENDEDOR = ['C.C.', 'C.E.', 'Pasaporte'] as const;
export const PERFIL_COMERCIAL: Perfil = 'Asesor comercial';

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
  /** HU-041: documento del vendedor del Asesor comercial. */
  vendedor_tipo_documento: string;
  vendedor_documento: string;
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
  vendedor_tipo_documento: 'C.C.',
  vendedor_documento: '',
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
    vendedor_tipo_documento: 'C.C.',
    vendedor_documento: '',
  };
}

/** HU-041: con el perfil comercial y sin vendedor enlazado, el documento es obligatorio. */
export function pideDocumentoVendedor(valores: UsuarioFormulario, conVendedor: boolean): boolean {
  return valores.rol === PERFIL_COMERCIAL && !conVendedor;
}

/**
 * Validación previa al envío: obligatorios y confirmación de contraseña (CA-2). La política de
 * contraseña y la unicidad las decide el API.
 */
export function validarUsuario(
  valores: UsuarioFormulario,
  { creando, conVendedor = false }: { creando: boolean; conVendedor?: boolean },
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
  if (pideDocumentoVendedor(valores, conVendedor) && valores.vendedor_documento.trim() === '') {
    errores.vendedor_documento = MENSAJE_OBLIGATORIO;
  }
  const hayPassword = valores.password !== '' || valores.password_confirmacion !== '';
  if (hayPassword && valores.password !== valores.password_confirmacion) {
    errores.password_confirmacion = MENSAJE_CONFIRMACION;
  }
  return errores;
}

/** Cuerpo para el API: la contraseña sólo viaja si se escribió; el documento del vendedor, sólo
 * para el Asesor comercial y si se escribió (vacío conserva el vendedor enlazado). */
export function cuerpoDe(valores: UsuarioFormulario) {
  const documento = valores.rol === PERFIL_COMERCIAL ? valores.vendedor_documento.trim() : '';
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
    vendedor_tipo_documento: documento === '' ? null : valores.vendedor_tipo_documento,
    vendedor_documento: documento === '' ? null : documento,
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
