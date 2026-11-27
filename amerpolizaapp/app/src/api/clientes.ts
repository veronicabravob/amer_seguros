/** Llamadas de clientes (HU-008..011) y utilidades de presentación. */

import { pedir } from './client';

export type TipoCliente = 'Persona' | 'Empresa' | 'Consorcio';
export type EstadoCliente = 'Prospecto' | 'Cliente' | 'Inactivo';

export const TIPOS_CLIENTE: TipoCliente[] = ['Persona', 'Empresa', 'Consorcio'];

/** Una fila del listado (`GET /api/clientes`). */
export type ClienteFila = {
  id: number;
  tipo: TipoCliente;
  nombre: string;
  tipo_documento: string;
  documento: string;
  telefono: string;
  correo: string;
  ciudad: string;
  estado: EstadoCliente;
  /** Pólizas asociadas: lo calcula el backend. */
  polizas: number;
  creado_en: string;
};

export type ConteosClientes = { todos: number } & Record<EstadoCliente, number>;

export type PaginaClientes = {
  resultados: ClienteFila[];
  /** Clientes que cumplen todos los filtros. */
  total: number;
  /** Todos los clientes de la agencia. */
  total_agencia: number;
  pagina: number;
  tam: number;
  paginas: number;
  /** Por estado, con la búsqueda, el tipo y la ciudad aplicados (no el estado). */
  conteos: ConteosClientes;
  ciudades: string[];
};

export type FiltrosClientes = {
  q?: string;
  estado?: EstadoCliente;
  tipo?: TipoCliente;
  ciudad?: string;
  pagina?: number;
};

export function listarClientes(
  filtros: FiltrosClientes = {},
  signal?: AbortSignal,
): Promise<PaginaClientes> {
  const q = filtros.q?.trim();
  return pedir<PaginaClientes>('/clientes', {
    query: {
      q: q === '' ? undefined : q,
      estado: filtros.estado,
      tipo: filtros.tipo,
      ciudad: filtros.ciudad || undefined,
      pagina: filtros.pagina,
    },
    signal,
  });
}

// --- presentación ----------------------------------------------------------------------------

/** CA-7: iniciales del avatar (dos primeras palabras). "Álvaro Salgado" → "ÁS". */
export function iniciales(nombre: string): string {
  const partes = nombre.replace(/[—-].*/, '').trim().split(/\s+/);
  return (((partes[0] || '')[0] || '') + ((partes[1] || '')[0] || '')).toUpperCase();
}

/** Clases del avatar y de la etiqueta de tipo (`.cav`, `.tp`), como el prototipo. */
export function clasesDeTipo(tipo: TipoCliente) {
  return {
    avatar: tipo === 'Empresa' ? 'emp' : tipo === 'Consorcio' ? 'con' : '',
    etiqueta: tipo === 'Empresa' ? 'tp-emp' : tipo === 'Consorcio' ? 'tp-con' : 'tp-per',
    texto: tipo.toUpperCase(),
  };
}

/** Números de página a mostrar en el `.pager`: como mucho cinco alrededor de la actual. */
export function paginasVisibles(actual: number, total: number): number[] {
  const desde = Math.max(1, Math.min(actual - 2, total - 4));
  const hasta = Math.min(total, desde + 4);
  return Array.from({ length: hasta - desde + 1 }, (_, i) => desde + i);
}

/** Clase del `StatusBadge` según el estado del cliente. */
export function claseDeEstado(estado: EstadoCliente): string {
  return estado === 'Cliente' ? 'st-vigente' : estado === 'Prospecto' ? 'st-vencer' : 'st-off';
}

// --- permisos (espejo de api/apps/clientes/permisos.py) -------------------------------------
// La interfaz sólo oculta acciones: el backend valida siempre.

const ROLES_EDICION = ['Administrador', 'Asesor comercial', 'Recepción'];
const ROLES_CAMBIO_ESTADO = ['Administrador', 'Asesor comercial'];

export function puedeEditarClientes(rol: string | undefined): boolean {
  return rol !== undefined && ROLES_EDICION.includes(rol);
}

export function puedeCambiarEstadoCliente(rol: string | undefined): boolean {
  return rol !== undefined && ROLES_CAMBIO_ESTADO.includes(rol);
}
