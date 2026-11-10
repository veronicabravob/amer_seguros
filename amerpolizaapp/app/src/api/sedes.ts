/** Llamadas de sedes (HU-007). */

import { pedir } from './client';

export type SedeApi = {
  id: number;
  nombre: string;
  correo: string;
  telefono: string;
  direccion: string;
  ciudad: string;
  es_principal: boolean;
  /** Usuarios asignados: lo calcula el backend, no se envía. */
  usuarios: number;
  creado_en: string;
};

export type SedeEntrada = Pick<
  SedeApi,
  'nombre' | 'correo' | 'telefono' | 'direccion' | 'ciudad' | 'es_principal'
>;

export function listarSedes(q: string, signal?: AbortSignal): Promise<SedeApi[]> {
  return pedir<SedeApi[]>('/sedes', { query: { q: q.trim() || undefined }, signal });
}

export function crearSede(datos: SedeEntrada): Promise<SedeApi> {
  return pedir<SedeApi>('/sedes', { metodo: 'POST', cuerpo: datos });
}

export function editarSede(id: number, datos: SedeEntrada): Promise<SedeApi> {
  return pedir<SedeApi>(`/sedes/${id}`, { metodo: 'PUT', cuerpo: datos });
}

export function marcarSedePrincipal(id: number): Promise<SedeApi> {
  return pedir<SedeApi>(`/sedes/${id}/principal`, { metodo: 'PATCH' });
}

export function eliminarSede(id: number): Promise<void> {
  return pedir<void>(`/sedes/${id}`, { metodo: 'DELETE' });
}
