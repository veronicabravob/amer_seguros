/** Exportación de los listados (HU-025, design D2 y D8). */

import { descargar } from './client';

export type ModuloExportable = 'polizas' | 'clientes';
export type FormatoExportacion = 'xlsx' | 'csv';

export type PedidoExportacion = {
  formato: FormatoExportacion;
  /** CA-2: si llega, sólo estos registros. */
  ids?: number[];
  /**
   * CA-1: los filtros del listado (los vacíos no viajan). HU-047: los de varios valores van como
   * lista, con la misma clave que en el listado (`ramo`, `ramo_excluir`…).
   */
  filtros?: Record<string, ValorFiltro>;
};

type ValorFiltro = string | number | (string | number)[] | null | undefined;

/** Quita los filtros vacíos (también las listas vacías) para que el backend no los reciba. */
export function filtrosLimpios(
  filtros: PedidoExportacion['filtros'] = {},
): Record<string, string | number | (string | number)[]> {
  const limpios: Record<string, string | number | (string | number)[]> = {};
  for (const [clave, valor] of Object.entries(filtros)) {
    if (valor === undefined || valor === null) continue;
    if (Array.isArray(valor)) {
      if (valor.length > 0) limpios[clave] = valor;
      continue;
    }
    if (typeof valor === 'string' && valor.trim() === '') continue;
    limpios[clave] = typeof valor === 'string' ? valor.trim() : valor;
  }
  return limpios;
}

/** Guarda un archivo en el equipo con un enlace temporal. */
export function guardarArchivo(blob: Blob, nombre: string): void {
  const url = URL.createObjectURL(blob);
  const enlace = document.createElement('a');
  enlace.href = url;
  enlace.download = nombre;
  document.body.appendChild(enlace);
  enlace.click();
  enlace.remove();
  // Se libera después: algunos navegadores leen la URL tras el clic.
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

/**
 * `POST /api/exportar/<modulo>` y descarga del archivo. Devuelve el nombre y cuántos registros
 * trae. Sin registros el API responde 409 `exportacion_vacia` (CA-5) y lanza `ApiError`.
 */
export async function exportar(
  modulo: ModuloExportable,
  pedido: PedidoExportacion,
): Promise<{ nombre: string; registros: number }> {
  const cuerpo = {
    formato: pedido.formato,
    ids: pedido.ids && pedido.ids.length > 0 ? pedido.ids : undefined,
    filtros: filtrosLimpios(pedido.filtros),
  };
  const archivo = await descargar(`/exportar/${modulo}`, { metodo: 'POST', cuerpo });
  const nombre = archivo.nombre ?? `${modulo}.${pedido.formato}`;
  guardarArchivo(archivo.blob, nombre);
  return { nombre, registros: Number(archivo.encabezados.get('X-Total-Registros') ?? 0) };
}
