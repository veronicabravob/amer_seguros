/** Acciones masivas (HU-024, design D3): una petición por lote con el resultado por id. */

import { pedir } from './client';
import type { ResultadoRegistro } from '../data/seleccion';

export type ModuloLote = 'polizas' | 'clientes';

export type ResultadoLote = {
  lote: string;
  accion: string;
  etiqueta: string;
  total: number;
  procesados: number;
  fallidos: number;
  resultados: ResultadoRegistro[];
};

/** `POST /api/<modulo>/acciones-masivas`. Como máximo 100 ids (una página). */
export function ejecutarLote(modulo: ModuloLote, accion: string, ids: number[]): Promise<ResultadoLote> {
  return pedir<ResultadoLote>(`/${modulo}/acciones-masivas`, {
    metodo: 'POST',
    cuerpo: { accion, ids },
  });
}
