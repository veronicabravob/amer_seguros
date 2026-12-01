/** HU-033 — módulo Cobros: listado Por cobrar (`GET /api/cobros/por-cobrar`). */

import { pedir } from './client';
import {
  claveDe,
  enConsulta,
  escribirSeleccion,
  id,
  leerSeleccion,
  unoDe,
  type Seleccion,
} from '../components/filtros/seleccion';
import type { EstadoCuota } from './expediente';

export type ChipPorCobrar = 'todas' | 'vencida' | 'parcial' | 'pendiente';
/** Un estado de cuota de los chips (sin «Todas»). */
export type EstadoChipCobro = Exclude<ChipPorCobrar, 'todas'>;

export type CuotaPorCobrar = {
  id: number;
  numero: number;
  total_cuotas: number;
  /** "3/12". */
  etiqueta: string;
  poliza_id: number;
  poliza_numero: string;
  ramo: string;
  cliente_id: number;
  cliente: string;
  documento: string;
  aseguradora_id: number;
  aseguradora: string;
  vendedor: string | null;
  fecha_vencimiento: string;
  valor: string;
  pagado: string;
  saldo: string;
  estado: Exclude<EstadoCuota, 'Pagada'>;
  dias_mora: number;
};

export type Opcion = { id: number; nombre: string };

export type PaginaPorCobrar = {
  resultados: CuotaPorCobrar[];
  total: number;
  pagina: number;
  tam: number;
  paginas: number;
  conteos: Record<ChipPorCobrar, number>;
  totales: { saldo: string; vencido: string };
  aseguradoras: Opcion[];
  vendedores: Opcion[];
};

/**
 * Filtros del listado; también viven en la URL para volver con los mismos (como HU-012). HU-047:
 * varios estados (chips), varias aseguradoras y vendedores, o «todos menos» (`_excluir`).
 */
export type EstadoPorCobrar = {
  q: string;
  /** Vacío: «Todas». */
  estado: EstadoChipCobro[];
  aseguradora: Seleccion;
  vendedor: Seleccion;
  desde: string;
  hasta: string;
  pagina: number;
};

const ESTADOS: EstadoChipCobro[] = ['vencida', 'parcial', 'pendiente'];
const FECHA = /^\d{4}-\d{2}-\d{2}$/;

const fecha = (valor: string | null) => (valor !== null && FECHA.test(valor) ? valor : '');

/** Lee los filtros desde `?q=&estado=&aseguradora=&vendedor=&desde=&hasta=&pagina=` (HU-047). */
export function leerPorCobrar(params: URLSearchParams): EstadoPorCobrar {
  return {
    q: params.get('q') ?? '',
    estado: leerSeleccion(params, 'estado', unoDe(ESTADOS)).valores,
    aseguradora: leerSeleccion(params, 'aseguradora', id),
    vendedor: leerSeleccion(params, 'vendedor', id),
    desde: fecha(params.get('desde')),
    hasta: fecha(params.get('hasta')),
    pagina: id(params.get('pagina') ?? '') ?? 1,
  };
}

/** Los filtros como parámetros de la URL, omitiendo los valores por defecto. */
export function escribirPorCobrar(e: EstadoPorCobrar): URLSearchParams {
  const params = new URLSearchParams();
  if (e.q.trim() !== '') params.set('q', e.q);
  for (const estado of e.estado) params.append('estado', estado);
  escribirSeleccion(params, 'aseguradora', e.aseguradora);
  escribirSeleccion(params, 'vendedor', e.vendedor);
  if (e.desde !== '') params.set('desde', e.desde);
  if (e.hasta !== '') params.set('hasta', e.hasta);
  if (e.pagina > 1) params.set('pagina', String(e.pagina));
  return params;
}

/** Clave estable de los filtros, para las dependencias de la consulta. */
export function clavePorCobrar(e: EstadoPorCobrar): string {
  return [e.q, e.estado.join('|'), claveDe(e.aseguradora), claveDe(e.vendedor), e.desde, e.hasta, e.pagina].join(';');
}

export function listarPorCobrar(e: EstadoPorCobrar, signal?: AbortSignal): Promise<PaginaPorCobrar> {
  const q = e.q.trim();
  return pedir<PaginaPorCobrar>('/cobros/por-cobrar', {
    query: {
      q: q !== '' ? q : undefined,
      estado: e.estado,
      ...enConsulta('aseguradora', e.aseguradora),
      ...enConsulta('vendedor', e.vendedor),
      desde: e.desde || undefined,
      hasta: e.hasta || undefined,
      pagina: e.pagina,
    },
    signal,
  });
}

/** Días de mora de la cuota: "1 día", "45 días" o "—" si no está vencida. */
export function textoDeMora(dias: number): string {
  if (dias <= 0) return '—';
  return `${dias} ${dias === 1 ? 'día' : 'días'}`;
}
