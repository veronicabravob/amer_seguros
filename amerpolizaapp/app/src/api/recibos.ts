/** HU-034 — recibos de caja y cuadre de caja (`/api/cobros/recibos…`, `/caja…`, `/cuadres…`). */

import { pedir } from './client';
import type { Opcion } from './cobros';
import {
  claveDe,
  enConsulta,
  escribirSeleccion,
  id,
  leerSeleccion,
  unoDe,
  type Seleccion,
} from '../components/filtros/seleccion';

export type EstadoRecibo = 'emitido' | 'anulado';
export type ChipRecibo = 'todos' | EstadoRecibo;

export type ReciboFila = {
  id: number;
  /** "RC01-000042": consecutivo por sede. */
  numero: string;
  fecha: string;
  sede_id: number;
  sede: string;
  cliente_id: number;
  cliente: string;
  documento: string;
  polizas: string[];
  valor: string;
  medio: string;
  medio_texto: string;
  estado: EstadoRecibo;
  estado_texto: string;
  cuadre_id: number | null;
  cuadre_fecha: string | null;
};

export type PaginaRecibos = {
  resultados: ReciboFila[];
  total: number;
  pagina: number;
  tam: number;
  paginas: number;
  conteos: Record<ChipRecibo, number>;
  sedes: Opcion[];
};

export type CuotaAbonada = { numero: number; etiqueta: string; fecha_vencimiento: string; valor: string };

export type PagoRecibo = {
  id: number;
  poliza_id: number;
  poliza_numero: string;
  aseguradora: string;
  ramo: string;
  fecha: string;
  valor: string;
  cuotas: CuotaAbonada[];
};

export type Recibo = ReciboFila & {
  consecutivo: number;
  tipo_documento: string;
  referencia: string;
  sede_detalle: { nombre: string; direccion: string; ciudad: string; telefono: string; correo: string };
  emitido_por: string | null;
  emitido_en: string;
  motivo_anulacion: string;
  anulado_en: string | null;
  anulado_por: string | null;
  cuadre_anulacion_id: number | null;
  pagos: PagoRecibo[];
  puede_anular: boolean;
};

export type TotalMedio = {
  medio: string;
  medio_texto: string;
  recibido: string;
  anulado: string;
  neto: string;
  recibos: number;
};

export type AnulacionPendiente = ReciboFila & { anulado_en: string | null; motivo_anulacion: string };

export type Caja = {
  estado: 'Abierta';
  sede_id: number;
  sede: string;
  fecha: string;
  desde: string | null;
  recibos: ReciboFila[];
  anulaciones: AnulacionPendiente[];
  total_recibido: string;
  total_anulado: string;
  total_neto: string;
  efectivo_esperado: string;
  por_medio: TotalMedio[];
  cerrada_hoy_id: number | null;
  puede_cerrar: boolean;
  sedes: Opcion[];
};

export type CuadreFila = {
  id: number;
  estado: 'Cerrado';
  sede_id: number;
  sede: string;
  fecha: string;
  total_recibido: string;
  total_anulado: string;
  total_neto: string;
  efectivo_esperado: string;
  efectivo_contado: string;
  /** Contado − esperado: negativa = faltante. */
  diferencia: string;
  cerrado_por: string | null;
  cerrado_en: string;
};

export type Cuadre = CuadreFila & {
  observacion: string;
  por_medio: TotalMedio[];
  recibos: ReciboFila[];
  anulaciones: AnulacionPendiente[];
};

export type PaginaCuadres = { resultados: CuadreFila[]; total: number; pagina: number; tam: number; paginas: number };

/** Filtros del listado de recibos; viven en la URL como los de Por cobrar (HU-047: varios). */
export type FiltrosRecibos = {
  q: string;
  /** Vacío: «Todos». */
  estado: EstadoRecibo[];
  sede: Seleccion;
  desde: string;
  hasta: string;
  pagina: number;
};

const ESTADOS: EstadoRecibo[] = ['emitido', 'anulado'];
const FECHA = /^\d{4}-\d{2}-\d{2}$/;

const fecha = (valor: string | null) => (valor !== null && FECHA.test(valor) ? valor : '');

export function leerFiltrosRecibos(params: URLSearchParams): FiltrosRecibos {
  return {
    q: params.get('q') ?? '',
    estado: leerSeleccion(params, 'estado', unoDe(ESTADOS)).valores,
    sede: leerSeleccion(params, 'sede', id),
    desde: fecha(params.get('desde')),
    hasta: fecha(params.get('hasta')),
    pagina: id(params.get('pagina') ?? '') ?? 1,
  };
}

export function escribirFiltrosRecibos(f: FiltrosRecibos): URLSearchParams {
  const params = new URLSearchParams();
  if (f.q.trim() !== '') params.set('q', f.q);
  for (const estado of f.estado) params.append('estado', estado);
  escribirSeleccion(params, 'sede', f.sede);
  if (f.desde !== '') params.set('desde', f.desde);
  if (f.hasta !== '') params.set('hasta', f.hasta);
  if (f.pagina > 1) params.set('pagina', String(f.pagina));
  return params;
}

/** Clave estable de los filtros, para las dependencias de la consulta. */
export function claveRecibos(f: FiltrosRecibos): string {
  return [f.q, f.estado.join('|'), claveDe(f.sede), f.desde, f.hasta, f.pagina].join(';');
}

export function listarRecibos(f: FiltrosRecibos, signal?: AbortSignal): Promise<PaginaRecibos> {
  const q = f.q.trim();
  return pedir<PaginaRecibos>('/cobros/recibos', {
    query: {
      q: q !== '' ? q : undefined,
      estado: f.estado,
      ...enConsulta('sede', f.sede),
      desde: f.desde || undefined,
      hasta: f.hasta || undefined,
      pagina: f.pagina,
    },
    signal,
  });
}

export function obtenerRecibo(id: number, signal?: AbortSignal): Promise<Recibo> {
  return pedir<Recibo>(`/cobros/recibos/${id}`, { signal });
}

export function anularRecibo(id: number, motivo: string): Promise<Recibo> {
  return pedir<Recibo>(`/cobros/recibos/${id}/anular`, { metodo: 'POST', cuerpo: { motivo } });
}

export function obtenerCaja(sede: number | null, signal?: AbortSignal): Promise<Caja> {
  return pedir<Caja>('/cobros/caja', { query: { sede: sede ?? undefined }, signal });
}

export type EntradaCierre = { sede_id: number; efectivo_contado: string | null; observacion: string };

export function cerrarCaja(entrada: EntradaCierre): Promise<Cuadre> {
  return pedir<Cuadre>('/cobros/caja/cerrar', { metodo: 'POST', cuerpo: entrada });
}

export function listarCuadres(sede: number | null, signal?: AbortSignal): Promise<PaginaCuadres> {
  return pedir<PaginaCuadres>('/cobros/cuadres', { query: { sede: sede ?? undefined }, signal });
}

export function obtenerCuadre(id: number, signal?: AbortSignal): Promise<Cuadre> {
  return pedir<Cuadre>(`/cobros/cuadres/${id}`, { signal });
}

/** Clase del badge del recibo. */
export function claseDeRecibo(estado: EstadoRecibo): string {
  return estado === 'anulado' ? 'st-vencida' : 'st-vigente';
}

/** "$ 10.000" o "−$ 10.000" (faltante) para la diferencia del cuadre. */
export function pesosConSigno(valor: string | number): string {
  const n = Math.round(Number(valor) || 0);
  const texto = '$ ' + new Intl.NumberFormat('es-CO').format(Math.abs(n));
  return n < 0 ? `−${texto}` : texto;
}

/** "Sobrante", "Faltante" o "Cuadra" según la diferencia. */
export function textoDiferencia(valor: string | number): string {
  const n = Math.round(Number(valor) || 0);
  if (n === 0) return 'Cuadra';
  return n > 0 ? 'Sobrante' : 'Faltante';
}

/** Diferencia en vivo del modal de cierre: contado − esperado (o `null` sin contado válido). */
export function diferenciaDe(contado: string | null, esperado: string): number | null {
  if (contado === null || contado === '' || !Number.isFinite(Number(contado))) return null;
  return Math.round((Number(contado) - Number(esperado)) * 100) / 100;
}
