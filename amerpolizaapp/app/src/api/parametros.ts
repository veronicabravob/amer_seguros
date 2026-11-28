/** Llamadas de los catálogos simples (HU-006): coberturas, motivos, estados de siniestro y tipos de afiliación. */

import { pedir } from './client';

export type RecursoCatalogo = 'coberturas' | 'motivos' | 'estados-siniestro' | 'tipos-afiliacion';

export type ElementoCatalogo = {
  id: number;
  nombre: string;
  activo: boolean;
  creado_en: string;
};

export type Cobertura = ElementoCatalogo;
export type TipoAfiliacion = ElementoCatalogo;
export type MotivoPoliza = ElementoCatalogo & {
  cancelacion: boolean;
  no_renovacion: boolean;
  anexo: boolean;
};
export type EstadoSiniestro = ElementoCatalogo & { color: string };

/** Lo que se envía al crear o editar: el nombre más los campos propios del catálogo. */
export type EntradaCatalogo = { nombre: string };
export type EntradaMotivo = EntradaCatalogo & Pick<MotivoPoliza, 'cancelacion' | 'no_renovacion' | 'anexo'>;
export type EntradaEstadoSiniestro = EntradaCatalogo & Pick<EstadoSiniestro, 'color'>;

const ruta = (recurso: RecursoCatalogo) => `/parametros/${recurso}`;

export function listarCatalogo<T extends ElementoCatalogo>(
  recurso: RecursoCatalogo,
  q: string,
  signal?: AbortSignal,
): Promise<T[]> {
  return pedir<T[]>(ruta(recurso), { query: { q: q.trim() || undefined }, signal });
}

export function crearEnCatalogo<T extends ElementoCatalogo>(
  recurso: RecursoCatalogo,
  datos: EntradaCatalogo,
): Promise<T> {
  return pedir<T>(ruta(recurso), { metodo: 'POST', cuerpo: datos });
}

export function editarEnCatalogo<T extends ElementoCatalogo>(
  recurso: RecursoCatalogo,
  id: number,
  datos: EntradaCatalogo,
): Promise<T> {
  return pedir<T>(`${ruta(recurso)}/${id}`, { metodo: 'PUT', cuerpo: datos });
}

export function cambiarEstadoEnCatalogo<T extends ElementoCatalogo>(
  recurso: RecursoCatalogo,
  id: number,
  activo: boolean,
): Promise<T> {
  return pedir<T>(`${ruta(recurso)}/${id}/estado`, { metodo: 'PATCH', cuerpo: { activo } });
}

export function eliminarDeCatalogo(recurso: RecursoCatalogo, id: number): Promise<void> {
  return pedir<void>(`${ruta(recurso)}/${id}`, { metodo: 'DELETE' });
}
