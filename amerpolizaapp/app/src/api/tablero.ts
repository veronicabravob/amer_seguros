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

// --- HU-022: bandeja "Requiere tu atención" -------------------------------------------------

export type TipoAtencion = 'vencida' | 'por_vencer' | 'renovacion' | 'cobro';
export type AccionAtencion = 'renovar' | 'contactar' | 'gestionar' | 'recordar';

export type ElementoAtencion = {
  poliza_id: number;
  numero: string;
  cliente_id: number;
  cliente: string;
  ramo: string;
  tipo: TipoAtencion;
  etiqueta_tipo: string;
  /** Clase del semáforo: `red` vencida, `amb` por vencer, `teal` renovación (CA-2). */
  color: 'red' | 'amb' | 'teal';
  dias_restantes: number;
  detalle: string;
  accion: AccionAtencion;
  etiqueta_accion: string;
};

export type Atencion = {
  total: number;
  por_tipo: Record<TipoAtencion, number>;
  /** Chip del listado para "Ver todo" (CA-6); `null` sin pendientes. */
  ver_todo: 'vencida' | 'por_vencer' | null;
  elementos: ElementoAtencion[];
};

export function obtenerAtencion(signal?: AbortSignal): Promise<Atencion> {
  return pedir<Atencion>('/dashboard/atencion', { signal });
}

/**
 * HU-022 CA-3: a dónde lleva "Renovar": el asistente de renovación precargado de HU-016. Si la
 * póliza ya no se puede renovar, esa pantalla lo dice y ofrece volver al detalle.
 */
export function rutaRenovacion(polizaId: number): string {
  return `/polizas/${polizaId}/renovar`;
}

/**
 * Pantalla que resuelve cada fila: renovar, la ficha del cliente, la póliza o, para un cobro
 * pendiente (HU-029 CA-5), la bitácora de cobro de la póliza.
 */
export function destinoDeAccion(e: Pick<ElementoAtencion, 'accion' | 'poliza_id' | 'cliente_id'>): string {
  if (e.accion === 'renovar') return rutaRenovacion(e.poliza_id);
  if (e.accion === 'contactar') return `/clientes/${e.cliente_id}`;
  if (e.accion === 'recordar') return `/polizas/${e.poliza_id}?tab=cobros`;
  return `/polizas/${e.poliza_id}`;
}

/** "Ver todo": el listado con el chip que indica el API. */
export function rutaVerTodo(verTodo: Atencion['ver_todo'] | undefined): string {
  return verTodo ? `/polizas?estado=${verTodo}` : '/polizas';
}

// --- HU-023: producción mensual y cartera por ramo ------------------------------------------

export type MesProduccion = {
  /** `AAAA-MM`. */
  mes: string;
  /** `Ene` … `Dic`. */
  etiqueta: string;
  /** Pólizas expedidas en el mes que no son renovación (la unidad del gráfico). */
  nuevas: number;
  renovaciones: number;
  prima: string;
  actual: boolean;
};

export type Produccion = {
  serie: MesProduccion[];
  mes_actual: number;
  /** % frente al mes anterior; `null` si el mes anterior fue cero. */
  variacion: number | null;
};

export type RamoCartera = {
  ramo: string;
  polizas: number;
  prima: string;
  /** `null` sin el permiso `comisiones.ver`. */
  comision: string | null;
  /** Barra frente al ramo de mayor prima (0–100). */
  porcentaje: number;
};

export function obtenerProduccion(meses = 6, signal?: AbortSignal): Promise<Produccion> {
  return pedir<Produccion>('/dashboard/produccion', { query: { meses }, signal });
}

export function obtenerCarteraRamo(signal?: AbortSignal): Promise<RamoCartera[]> {
  return pedir<RamoCartera[]>('/dashboard/cartera-ramo', { signal });
}
