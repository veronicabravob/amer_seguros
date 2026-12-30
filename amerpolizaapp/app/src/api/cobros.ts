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
  /** HU-060 CA-4b: el recibo de la aseguradora de esa cuota (cambia cada mes). */
  numero_recibo_aseguradora?: string;
  /** HU-060: placas de los vehículos activos de la póliza. */
  placas?: string[];
  /** HU-060 CA-9: la aseguradora tiene link de pago. */
  link_pago?: boolean;
  /** HU-060 RN-2: último recordatorio enviado de la cuota. */
  ultimo_recordatorio?: string | null;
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
  /** HU-060 CA-1: atajo «Próximos N días» (0 = sin atajo). */
  proximos: number;
  pagina: number;
};

/** HU-060 P-2: días del atajo «Próximos 10 días». */
export const DIAS_PROXIMOS = 10;

const ESTADOS: EstadoChipCobro[] = ['vencida', 'parcial', 'pendiente'];
const FECHA = /^\d{4}-\d{2}-\d{2}$/;

const fecha = (valor: string | null) => (valor !== null && FECHA.test(valor) ? valor : '');

/** `?proximos=` entre 1 y 60; cualquier otra cosa, sin atajo. */
function proximosDe(valor: string | null): number {
  const n = Number(valor);
  return Number.isInteger(n) && n >= 1 && n <= 60 ? n : 0;
}

/** Lee los filtros desde `?q=&estado=&aseguradora=&vendedor=&desde=&hasta=&pagina=` (HU-047). */
export function leerPorCobrar(params: URLSearchParams): EstadoPorCobrar {
  return {
    q: params.get('q') ?? '',
    estado: leerSeleccion(params, 'estado', unoDe(ESTADOS)).valores,
    aseguradora: leerSeleccion(params, 'aseguradora', id),
    vendedor: leerSeleccion(params, 'vendedor', id),
    desde: fecha(params.get('desde')),
    hasta: fecha(params.get('hasta')),
    proximos: proximosDe(params.get('proximos')),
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
  if (e.proximos > 0) params.set('proximos', String(e.proximos));
  if (e.pagina > 1) params.set('pagina', String(e.pagina));
  return params;
}

/** Clave estable de los filtros, para las dependencias de la consulta. */
export function clavePorCobrar(e: EstadoPorCobrar): string {
  return [e.q, e.estado.join('|'), claveDe(e.aseguradora), claveDe(e.vendedor), e.desde, e.hasta, e.proximos, e.pagina].join(';');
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
      proximos: e.proximos > 0 ? e.proximos : undefined,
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

// --- HU-060: recordatorios de pago ------------------------------------------------------------

export type ClavePlantilla = 'recordatorio' | 'riesgo_cancelacion' | 'varias_polizas';

export type PlantillaCobro = {
  clave: ClavePlantilla;
  nombre: string;
  descripcion: string;
  texto: string;
  /** Sin editar: usa el texto de fábrica. */
  por_omision: boolean;
  /** Campos que admite, sin llaves. */
  campos: string[];
};

export type Recordatorio = {
  plantilla: ClavePlantilla;
  texto: string;
  /** Con indicativo, sólo dígitos; vacío si el cliente no tiene teléfono. */
  telefono: string;
  enlace_whatsapp: string;
  avisos: string[];
  /** RN-1: por qué no se puede enviar (el cliente no autorizó los avisos de cobro). */
  bloqueo: string | null;
  /** RN-2: último envío de esta plantilla. */
  enviado_en: string | null;
  cuotas: number[];
};

/** Plantillas que se ofrecen para una sola cuota. */
export const PLANTILLAS_CUOTA: readonly { valor: ClavePlantilla; texto: string }[] = [
  { valor: 'recordatorio', texto: 'Recordatorio de pago' },
  { valor: 'riesgo_cancelacion', texto: 'Riesgo de cancelación' },
];

export function listarPlantillas(signal?: AbortSignal): Promise<PlantillaCobro[]> {
  return pedir<PlantillaCobro[]>('/cobros/plantillas', { signal });
}

export function guardarPlantilla(clave: ClavePlantilla, texto: string): Promise<PlantillaCobro> {
  return pedir<PlantillaCobro>(`/cobros/plantillas/${clave}`, { metodo: 'PUT', cuerpo: { texto } });
}

export function restaurarPlantilla(clave: ClavePlantilla): Promise<PlantillaCobro> {
  return pedir<PlantillaCobro>(`/cobros/plantillas/${clave}`, { metodo: 'DELETE' });
}

export function recordatorioDeCuota(
  cuotaId: number,
  plantilla?: ClavePlantilla,
  signal?: AbortSignal,
): Promise<Recordatorio> {
  return pedir<Recordatorio>(`/cobros/cuotas/${cuotaId}/recordatorio`, { query: { plantilla }, signal });
}

export function recordatorioDeCliente(clienteId: number, dias?: number, signal?: AbortSignal): Promise<Recordatorio> {
  return pedir<Recordatorio>(`/cobros/clientes/${clienteId}/recordatorio`, { query: { dias }, signal });
}

export function registrarRecordatorio(
  cuotas: number[],
  plantilla: ClavePlantilla,
  confirmar = false,
): Promise<{ registrados: number; plantilla: ClavePlantilla }> {
  return pedir('/cobros/recordatorios', { metodo: 'POST', cuerpo: { cuotas, plantilla, confirmar } });
}

export function cambiarReciboCuota(
  cuotaId: number,
  numero: string,
): Promise<{ id: number; numero_recibo_aseguradora: string }> {
  return pedir(`/cobros/cuotas/${cuotaId}/recibo`, {
    metodo: 'PATCH',
    cuerpo: { numero_recibo_aseguradora: numero.trim() },
  });
}

/** `{cliente}` → inserta el campo en la posición del cursor del texto. */
export function insertarCampo(texto: string, campo: string, inicio: number, fin: number = inicio): string {
  return `${texto.slice(0, inicio)}{${campo}}${texto.slice(fin)}`;
}

/** HU-060 RN-2: fecha y hora del API → «dd/mm/aaaa» en la hora local; vacío si no es válida. */
export function diaLocal(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  const dos = (n: number) => String(n).padStart(2, '0');
  return `${dos(d.getDate())}/${dos(d.getMonth() + 1)}/${d.getFullYear()}`;
}
