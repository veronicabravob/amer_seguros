/** Llamadas del tablero (HU-021). */

import { pedir } from './client';

/** Un indicador de conteo con su comparativo al cierre del mes anterior. */
export type IndicadorConteo = {
  valor: number;
  anterior: number;
  /** % con un decimal; `null` sin historia (CA-3). */
  variacion: number | null;
};

/** Un indicador en pesos: los valores llegan como texto decimal ("4812000000.00"). */
export type IndicadorDinero = {
  valor: string;
  anterior: string;
  variacion: number | null;
};

export type Kpis = {
  fecha_corte: string;
  fecha_comparacion: string;
  /** `propia` para el asesor comercial (HU-021 CA-4), `agencia` para los demás. */
  alcance: 'agencia' | 'propia';
  polizas_activas: IndicadorConteo;
  prima_cartera: IndicadorDinero;
  por_vencer: IndicadorConteo;
  renovaciones_abiertas: IndicadorConteo & { vencidas: number };
};

export function obtenerKpis(signal?: AbortSignal): Promise<Kpis> {
  return pedir<Kpis>('/dashboard/kpis', { signal });
}
