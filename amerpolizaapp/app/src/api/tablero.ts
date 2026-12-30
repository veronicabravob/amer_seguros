/** Llamada del tablero renovado (HU-038): un solo resumen con todos los bloques. */

import { enCache } from './cache';
import { pedir } from './client';
import { enConsulta, escribirSeleccion, id, leerSeleccion, type Seleccion } from '../components/filtros/seleccion';

/** Los valores en pesos llegan como texto decimal ("4812000000.00"). */
type Pesos = string;

export type ConteoComparado = {
  valor: number;
  /** Valor al cierre del mes anterior. */
  anterior: number;
  /** % con un decimal; `null` si el anterior es cero. */
  variacion: number | null;
};

export type DineroComparado = {
  valor: Pesos;
  /** Mismo periodo del mes anterior. */
  anterior: Pesos;
  variacion: number | null;
};

export type Indicadores = {
  polizas_vigentes: ConteoComparado;
  primas_mes: DineroComparado & { polizas: number };
  /** `null` sin `comisiones.ver`. */
  comisiones_mes: DineroComparado | null;
  /** `null` sin `cobros.ver`. */
  cartera: { saldo: Pesos; vencido: Pesos; cuotas_vencidas: number } | null;
  renovaciones: { polizas: number; prima: Pesos; vencidas_sin_renovar: number };
};

export type MesProduccion = {
  /** `AAAA-MM`. */
  mes: string;
  /** `Ene` … `Dic`. */
  etiqueta: string;
  polizas: number;
  renovaciones: number;
  prima: Pesos;
  /** `null` sin `comisiones.ver`. */
  comision: Pesos | null;
  actual: boolean;
};

export type Ventana = { desde: number; hasta: number; polizas: number; prima: Pesos };

export type Renovaciones = {
  ventanas: Ventana[];
  resultado: {
    dias: number;
    renovadas: number;
    sin_renovar: number;
    no_renovables: number;
    /** `null` si no hubo vencimientos. */
    porcentaje_renovado: number | null;
  };
};

export type ClaveTramo = 'al_dia' | 'd1_30' | 'd31_60' | 'd60';

export type CarteraEdades = {
  saldo: Pesos;
  tramos: { clave: ClaveTramo; etiqueta: string; saldo: Pesos; cuotas: number; porcentaje: number }[];
};

export type Grupo = {
  nombre: string;
  /** En «Otros», cuántos grupos suma. */
  otros: number;
  polizas: number;
  prima: Pesos;
  comision: Pesos | null;
  /** % de la prima vigente. */
  porcentaje: number;
};

export type Composicion = {
  aseguradoras: Grupo[];
  ramos: Grupo[];
  /** `null` con cartera propia (asesor comercial). */
  vendedores: Grupo[] | null;
};

export type Compromiso = { poliza_id: number; numero: string; cliente: string; saldo: Pesos; fecha: string };

export type ParaHoy = {
  vencidas: number;
  por_vencer: number;
  /** `null` sin `cobros.registrar`. */
  cuotas_vencidas: { cuotas: number; saldo: Pesos } | null;
  /** HU-060 CA-2: cuotas con saldo que vencen de hoy a hoy + `dias`. `null` sin `cobros.ver`. */
  cuotas_por_vencer?: { cuotas: number; saldo: Pesos; dias: number } | null;
  /** `null` sin `cobros.ver`. */
  compromisos: { total: number; elementos: Compromiso[] } | null;
};

export type Resumen = {
  fecha_corte: string;
  /** `propia` para el asesor comercial, `agencia` para los demás. */
  alcance: 'agencia' | 'propia';
  indicadores: Indicadores;
  produccion: { serie: MesProduccion[]; prima_total: Pesos };
  renovaciones: Renovaciones;
  /** `null` sin `cobros.ver`. */
  cartera: CarteraEdades | null;
  composicion: Composicion;
  para_hoy: ParaHoy;
};

// --- filtros del tablero (HU-047 D6) ----------------------------------------------------------

export type FiltrosTablero = {
  aseguradora: Seleccion;
  ramo: Seleccion;
  vendedor: Seleccion;
};

export const CLAVES_FILTRO_TABLERO = ['aseguradora', 'ramo', 'vendedor'] as const;

/** Lee los filtros desde `?aseguradora=…&ramo_excluir=…` (convención común de HU-047). */
export function leerFiltrosTablero(params: URLSearchParams): FiltrosTablero {
  return {
    aseguradora: leerSeleccion(params, 'aseguradora', id),
    ramo: leerSeleccion(params, 'ramo', id),
    vendedor: leerSeleccion(params, 'vendedor', id),
  };
}

export function escribirFiltrosTablero(f: FiltrosTablero): URLSearchParams {
  const params = new URLSearchParams();
  for (const clave of CLAVES_FILTRO_TABLERO) escribirSeleccion(params, clave, f[clave]);
  return params;
}

export function obtenerResumen(signal?: AbortSignal, filtros?: FiltrosTablero): Promise<Resumen> {
  const query = filtros
    ? {
        ...enConsulta('aseguradora', filtros.aseguradora),
        ...enConsulta('ramo', filtros.ramo),
        ...enConsulta('vendedor', filtros.vendedor),
      }
    : undefined;
  return pedir<Resumen>('/dashboard/resumen', { query, signal });
}

export type OpcionApi = { id: number; nombre: string };

/** Opciones de los filtros (`GET /api/dashboard/opciones`); vendedores vacía con cartera propia. */
export type OpcionesTablero = {
  aseguradoras: OpcionApi[];
  ramos: OpcionApi[];
  vendedores: OpcionApi[];
};

/** Se piden una vez y se reutilizan (catálogos pequeños, `api/cache.ts`). */
export function obtenerOpciones(): Promise<OpcionesTablero> {
  return enCache('tablero-opciones', () => pedir<OpcionesTablero>('/dashboard/opciones'));
}

/** Enlaces de «Para hoy» (HU-038 D7): los listados filtrados que ya existen. */
export const RUTAS_PARA_HOY = {
  vencidas: '/polizas?estado=vencida',
  porVencer: '/polizas?estado=por_vencer',
  cuotasVencidas: '/cobros?estado=vencida',
  porCobrar: '/cobros',
} as const;

/** HU-060 CA-2: Por cobrar con el atajo «Próximos N días». */
export function rutaCuotasPorVencer(dias: number): string {
  return `/cobros?proximos=${dias}`;
}

/** La bitácora de cobro de la póliza (HU-029 CA-5). */
export function rutaCompromiso(polizaId: number): string {
  return `/polizas/${polizaId}?tab=cobros`;
}

/**
 * Tres o cuatro marcas redondas del eje de un gráfico en pesos (1, 2 o 5 × 10ⁿ), de cero al
 * primer múltiplo que cubre `mayor`. Con `mayor` cero devuelve `[0]`.
 */
export function marcasEje(mayor: number): number[] {
  if (!(mayor > 0)) return [0];
  const crudo = mayor / 3;
  const potencia = 10 ** Math.floor(Math.log10(crudo));
  const paso = [1, 2, 5, 10].map((m) => m * potencia).find((p) => p * 3 >= mayor) ?? 10 * potencia;
  const marcas = [];
  for (let v = 0; v < mayor + paso; v += paso) marcas.push(v);
  return marcas;
}

// --- fechas de los textos del tablero ---------------------------------------------------------

const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
const MESES_LARGOS = [
  'enero',
  'febrero',
  'marzo',
  'abril',
  'mayo',
  'junio',
  'julio',
  'agosto',
  'septiembre',
  'octubre',
  'noviembre',
  'diciembre',
];

/** "2026-11-29" → números, sin pasar por la zona horaria del navegador. */
function partes(fecha: string) {
  const [anio, mes, dia] = fecha.split('-').map(Number);
  return { anio, mes, dia };
}

/** D2: "1–29 oct", el mismo periodo del mes anterior (cortado en su último día). */
export function periodoAnterior(fechaCorte: string): string {
  const { anio, mes, dia } = partes(fechaCorte);
  const ultimo = new Date(Date.UTC(anio, mes - 1, 0)).getUTCDate();
  return `1–${Math.min(dia, ultimo)} ${MESES[(mes + 10) % 12]}`;
}

/** "oct": el mes cuyo cierre se compara con las pólizas vigentes de hoy. */
export function cierreAnterior(fechaCorte: string): string {
  return MESES[(partes(fechaCorte).mes + 10) % 12];
}

/** "29 de noviembre de 2026". */
export function fechaLarga(fecha: string): string {
  const { anio, mes, dia } = partes(fecha);
  return `${dia} de ${MESES_LARGOS[mes - 1]} de ${anio}`;
}

/** "2026-11" → "noviembre 2026". */
export function nombreDeMes(mes: string): string {
  const { anio, mes: numero } = partes(`${mes}-01`);
  return `${MESES_LARGOS[numero - 1]} ${anio}`;
}
