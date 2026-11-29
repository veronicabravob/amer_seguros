/** HU-033 — módulo Cobros: listado Por cobrar (`GET /api/cobros/por-cobrar`). */

import { pedir } from './client';
import type { EstadoCuota } from './expediente';

export type ChipPorCobrar = 'todas' | 'vencida' | 'parcial' | 'pendiente';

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

/** Filtros del listado; también viven en la URL para volver con los mismos (como HU-012). */
export type EstadoPorCobrar = {
  q: string;
  estado: ChipPorCobrar;
  aseguradora: number | null;
  vendedor: number | null;
  desde: string;
  hasta: string;
  pagina: number;
};

const CHIPS: ChipPorCobrar[] = ['todas', 'vencida', 'parcial', 'pendiente'];
const FECHA = /^\d{4}-\d{2}-\d{2}$/;

function entero(valor: string | null): number | null {
  if (valor === null || !/^\d+$/.test(valor)) return null;
  const n = Number(valor);
  return n > 0 ? n : null;
}

const fecha = (valor: string | null) => (valor !== null && FECHA.test(valor) ? valor : '');

/** Lee los filtros desde `?q=&estado=&aseguradora=&vendedor=&desde=&hasta=&pagina=`. */
export function leerPorCobrar(params: URLSearchParams): EstadoPorCobrar {
  const estado = params.get('estado') as ChipPorCobrar | null;
  return {
    q: params.get('q') ?? '',
    estado: estado !== null && CHIPS.includes(estado) ? estado : 'todas',
    aseguradora: entero(params.get('aseguradora')),
    vendedor: entero(params.get('vendedor')),
    desde: fecha(params.get('desde')),
    hasta: fecha(params.get('hasta')),
    pagina: entero(params.get('pagina')) ?? 1,
  };
}

/** Los filtros como parámetros de la URL, omitiendo los valores por defecto. */
export function escribirPorCobrar(e: EstadoPorCobrar): URLSearchParams {
  const params = new URLSearchParams();
  if (e.q.trim() !== '') params.set('q', e.q);
  if (e.estado !== 'todas') params.set('estado', e.estado);
  if (e.aseguradora !== null) params.set('aseguradora', String(e.aseguradora));
  if (e.vendedor !== null) params.set('vendedor', String(e.vendedor));
  if (e.desde !== '') params.set('desde', e.desde);
  if (e.hasta !== '') params.set('hasta', e.hasta);
  if (e.pagina > 1) params.set('pagina', String(e.pagina));
  return params;
}

export function listarPorCobrar(e: EstadoPorCobrar, signal?: AbortSignal): Promise<PaginaPorCobrar> {
  const q = e.q.trim();
  return pedir<PaginaPorCobrar>('/cobros/por-cobrar', {
    query: {
      q: q !== '' ? q : undefined,
      estado: e.estado !== 'todas' ? e.estado : undefined,
      aseguradora: e.aseguradora ?? undefined,
      vendedor: e.vendedor ?? undefined,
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
