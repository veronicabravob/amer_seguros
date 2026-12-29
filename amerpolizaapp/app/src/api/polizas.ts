/** Llamadas de pólizas (HU-012) y utilidades de presentación. */

import { pedir } from './client';
import {
  claveDe,
  enConsulta,
  escribirSeleccion,
  id,
  leerSeleccion,
  todos,
  unoDe,
  type Seleccion,
} from '../components/filtros/seleccion';
import type { DocumentoPoliza } from './documentos';

/** Chip de estado del listado (`?estado=`). `todas` no viaja al API. HU-045: `cancelada`. */
export type EstadoFiltro = 'vigente' | 'por_vencer' | 'vencida' | 'no_renovable' | 'nueva' | 'cancelada';
export type ChipPoliza = 'todas' | EstadoFiltro;

/** Estado de vigencia calculado por el backend, o el ciclo de vida si no está Vigente. */
/** HU-064: «No renovable» = vencida marcada como no renovable (gris, como Cancelada y Renovada). */
export type EstadoVigencia = 'Vigente' | 'Por vencer' | 'Vencida' | 'No renovable' | 'Cancelada' | 'Renovada';

/** Una fila del listado (`GET /api/polizas`). El listado nunca trae comisiones. */
export type PolizaFila = {
  id: number;
  numero: string;
  tipo: string;
  riesgo: string;
  cliente_id: number;
  cliente: string;
  documento: string;
  aseguradora_id: number;
  aseguradora: string;
  ramo_id: number;
  ramo: string;
  /** Prima anual con IVA, en texto decimal ("14880000.00"). */
  prima_total: string;
  fecha_inicio: string;
  fecha_fin: string;
  estado: string;
  estado_vigencia: EstadoVigencia;
  /** Negativo si ya venció. */
  dias_restantes: number;
  /** % de la vigencia transcurrido, 0–100. */
  avance: number;
  etiqueta_dias: string;
  nueva: boolean;
  renovacion: boolean;
  asesor: string | null;
  /** HU-032: documentos obligatorios de su línea que le faltan. */
  documentos_pendientes: DocumentoPoliza[];
};

export type ConteosPolizas = Record<ChipPoliza, number>;

export type Opcion = { id: number; nombre: string };

export type PaginaPolizas = {
  resultados: PolizaFila[];
  /** Pólizas que cumplen todos los filtros. */
  total: number;
  /** Todas las pólizas visibles para el usuario. */
  total_agencia: number;
  pagina: number;
  tam: number;
  paginas: number;
  /** Por chip, con los demás filtros aplicados. */
  conteos: ConteosPolizas;
  aseguradoras: Opcion[];
  ramos: Opcion[];
};

export type FiltrosPolizas = {
  q?: string;
  /** HU-047: uno o varios chips (vacío, sin definir o `todas`: sin filtro de estado). */
  estado?: ChipPoliza | EstadoFiltro[];
  aseguradora?: Seleccion;
  ramo?: Seleccion;
  /** HU-032: sólo las pólizas con documentos pendientes. */
  documentos?: FiltroDocumentos | null;
  pagina?: number;
};

export type FiltroDocumentos = 'pendientes';

export function listarPolizas(
  filtros: FiltrosPolizas = {},
  signal?: AbortSignal,
): Promise<PaginaPolizas> {
  const q = filtros.q?.trim();
  return pedir<PaginaPolizas>('/polizas', {
    query: {
      q: q ? q : undefined,
      estado: filtros.estado === 'todas' ? undefined : filtros.estado,
      ...enConsulta('aseguradora', filtros.aseguradora ?? todos()),
      ...enConsulta('ramo', filtros.ramo ?? todos()),
      documentos: filtros.documentos ?? undefined,
      pagina: filtros.pagina,
    },
    signal,
  });
}

// --- filtros en la URL (HU-012 design D7) ---------------------------------------------------

export type Vista = 'tabla' | 'tarjetas';

export type EstadoListado = {
  /** HU-047: chips encendidos; vacío es «Todas». */
  estado: EstadoFiltro[];
  aseguradora: Seleccion;
  ramo: Seleccion;
  documentos: FiltroDocumentos | null;
  vista: Vista;
  pagina: number;
};

const ESTADOS: EstadoFiltro[] = ['vigente', 'por_vencer', 'vencida', 'no_renovable', 'nueva', 'cancelada'];

/**
 * Lee los filtros del listado desde `?estado=&aseguradora=&ramo=&documentos=&vista=&pagina=`, con
 * la convención común de HU-047 (`?estado=vigente&estado=vencida`, `?ramo_excluir=3`).
 */
export function leerListado(params: URLSearchParams): EstadoListado {
  return {
    estado: leerSeleccion(params, 'estado', unoDe(ESTADOS)).valores,
    aseguradora: leerSeleccion(params, 'aseguradora', id),
    ramo: leerSeleccion(params, 'ramo', id),
    documentos: params.get('documentos') === 'pendientes' ? 'pendientes' : null,
    vista: params.get('vista') === 'tarjetas' ? 'tarjetas' : 'tabla',
    pagina: id(params.get('pagina') ?? '') ?? 1,
  };
}

/** Los filtros como parámetros de la URL, omitiendo los valores por defecto. */
export function escribirListado(estado: EstadoListado): URLSearchParams {
  const params = new URLSearchParams();
  for (const e of estado.estado) params.append('estado', e);
  escribirSeleccion(params, 'aseguradora', estado.aseguradora);
  escribirSeleccion(params, 'ramo', estado.ramo);
  if (estado.documentos !== null) params.set('documentos', estado.documentos);
  if (estado.vista !== 'tabla') params.set('vista', estado.vista);
  if (estado.pagina > 1) params.set('pagina', String(estado.pagina));
  return params;
}

/** Clave estable de los filtros que van al API, para las dependencias de la consulta. */
export function claveListado(e: EstadoListado): string {
  return [e.estado.join('|'), claveDe(e.aseguradora), claveDe(e.ramo), e.documentos ?? '', e.pagina].join(';');
}

// --- presentación ----------------------------------------------------------------------------

/** Clase del `.badge` según el estado de vigencia (`st-off`, gris, para Cancelada, Renovada y No renovable). */
export function claseDeVigencia(estado: EstadoVigencia): string {
  if (estado === 'Vigente') return 'st-vigente';
  if (estado === 'Por vencer') return 'st-vencer';
  if (estado === 'Vencida') return 'st-vencida';
  return 'st-off';
}

/** Color de la barra de avance, como el prototipo. */
export function colorDeVigencia(estado: EstadoVigencia): string {
  if (estado === 'Vigente') return 'var(--grn)';
  if (estado === 'Por vencer') return 'var(--amb)';
  if (estado === 'Vencida') return 'var(--red)';
  return 'var(--mut)';
}

const MESES = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic'];

/**
 * "2026-02-01" → "01 Feb 2026". Se arma con el texto de la fecha y no con `new Date()`: una
 * fecha sin hora se interpretaría en UTC y en Colombia saldría el día anterior.
 */
export function fechaDeDia(iso: string): string {
  const partes = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  if (partes === null) return '';
  const [, anio, mes, dia] = partes;
  const indice = Number(mes) - 1;
  if (indice < 0 || indice > 11) return '';
  return `${dia} ${MESES[indice]} ${anio}`;
}

// --- detalle (HU-013) -----------------------------------------------------------------------

/**
 * Liquidación de la póliza (HU-015), en texto decimal ("12504202.00"). Comisión, retenciones y
 * comisión neta en `null` para quien no tiene `comisiones.ver` (HU-020 RN-2).
 */
export type Liquidacion = {
  prima_neta: string;
  iva_prima: string;
  gastos_expedicion: string;
  iva_gastos: string;
  pct_iva: string;
  valor_iva: string;
  prima_total: string;
  total_pagar: string;
  valor_asegurado: string;
  pct_comision: string | null;
  valor_comision: string | null;
  pct_retencion: string | null;
  valor_retencion: string | null;
  pct_retencion_iva: string | null;
  valor_retencion_iva: string | null;
  pct_retencion_ica: string | null;
  valor_retencion_ica: string | null;
  comision_neta: string | null;
};

export type ModoPrima = 'neta' | 'total';

/** `POST /api/polizas/liquidar`: los opcionales ausentes toman la propuesta del ramo y la aseguradora. */
export type EntradaLiquidacion = {
  ramo_id: number;
  aseguradora_id: number;
  prima: string;
  modo?: ModoPrima;
  gastos_expedicion?: string | null;
  pct_iva?: string | null;
  pct_comision?: string | null;
  valor_asegurado?: string | null;
};

export type LiquidacionCalculada = Liquidacion & {
  modo: ModoPrima;
  aplica_iva: boolean;
  calcular_iva_gastos: boolean;
  base_comision: 'prima_neta';
};

/** Previsualiza la liquidación sin guardar (HU-015 RN-1: todo cálculo es del backend). */
export function liquidarPoliza(
  entrada: EntradaLiquidacion,
  signal?: AbortSignal,
): Promise<LiquidacionCalculada> {
  return pedir<LiquidacionCalculada>('/polizas/liquidar', { metodo: 'POST', cuerpo: entrada, signal });
}

/** Suma de las tres retenciones guardadas, o `null` si no se pueden ver. */
export function totalRetenciones(liq: Liquidacion): number | null {
  if (liq.valor_retencion === null || liq.valor_retencion_iva === null || liq.valor_retencion_ica === null) {
    return null;
  }
  return Number(liq.valor_retencion) + Number(liq.valor_retencion_iva) + Number(liq.valor_retencion_ica);
}

export type ParteApi = {
  id: number;
  nombre: string;
  tipo_documento: string;
  documento: string;
  tipo_persona: 'Natural' | 'Jurídica';
};

/** HU-054 CA-7: la póliza guarda el total; esto separa la emisión de los anexos (con signo). */
export type AnexosValores = {
  cantidad: number;
  prima_neta_inicial: string;
  prima_neta_anexos: string;
  prima_total_inicial: string;
  prima_total_anexos: string;
};

/** `GET /api/polizas/{id}`. Comisión en `null` para quien no tiene `comisiones.ver`. */
export type PolizaDetalle = PolizaFila & {
  fecha_expedicion: string | null;
  renovable: boolean;
  forma_pago: string;
  /** HU-033: texto de la periodicidad del pago. */
  periodicidad: string | null;
  asesor_id: number | null;
  sede: string | null;
  tomador: ParteApi;
  asegurado: ParteApi;
  relacion: string;
  beneficiario: { aplica: boolean; nombre: string; documento: string; en_remision: boolean };
  liquidacion: Liquidacion;
  /** HU-054 CA-7: prima inicial y de los anexos; `null` sin anexos con prima. */
  anexos_valores?: AnexosValores | null;
  /** HU-050: `riesgos` son los activos de la colectiva. */
  contadores: { anexos: number; archivos: number; siniestros: number; riesgos?: number };
  /** HU-020 CA-2: ¿puede este usuario editar esta póliza? */
  puede_editar: boolean;
  /** HU-016: ¿se puede renovar? y, si no, por qué. */
  renovar: { disponible: boolean; motivo: string };
  /** HU-027 CA-4: ¿admite anexos? y, si no, por qué. */
  anexos: { disponible: boolean; motivo: string };
  /** HU-016 RN-2: cadena de renovaciones. */
  poliza_origen: { id: number; numero: string } | null;
  renovaciones: { id: number; numero: string }[];
  /** HU-032 D6: los que exige su línea y los que le faltan. */
  documentos: { exigidos: DocumentoPoliza[]; pendientes: DocumentoPoliza[] };
  /** HU-044 D4: notas libres de la póliza. */
  observaciones: string;
  /** HU-045: ¿se puede cancelar? y, si no, por qué. */
  cancelar: { disponible: boolean; motivo: string };
  /** HU-045: ¿tiene este usuario `polizas.cancelar`? */
  puede_cancelar: boolean;
  /** HU-045: la cancelación, si está cancelada (`importada`: vino del sistema anterior, sin datos). */
  cancelacion: Cancelacion | null;
  /** HU-045 D8: ¿se puede reactivar? (sólo las canceladas). */
  reactivar: { disponible: boolean; motivo: string };
};

export type Cancelacion = {
  fecha: string | null;
  motivo: string | null;
  observacion: string;
  usuario: string | null;
  registrada_en: string | null;
  importada: boolean;
  /** HU-045 D7: devolución de prima a prorrata (sugerida y registrada) y ajuste de comisión. */
  dias_vigencia: number | null;
  dias_no_causados: number | null;
  devolucion_sugerida: string | null;
  valor_devolucion: string | null;
  /** Sólo con `comisiones.ver`. */
  ajuste_comision: string | null;
};

/** HU-045: lo que pide el diálogo «Cancelar póliza». Valores vacíos = los sugeridos. */
export type EntradaCancelacion = {
  fecha: string;
  motivo_id: number | null;
  observacion: string;
  valor_devolucion?: string | null;
  ajuste_comision?: string | null;
};

/** HU-045 D7: `GET /api/polizas/{id}/cancelacion/propuesta?fecha=`. */
export type PropuestaCancelacion = {
  dias_vigencia: number;
  dias_causados: number;
  dias_no_causados: number;
  prima_neta_no_causada: string;
  iva_no_causado: string;
  total_devolver: string;
  /** Sólo con `comisiones.ver`. */
  ajuste_comision: string | null;
};

export function propuestaCancelacion(id: number, fecha: string, signal?: AbortSignal): Promise<PropuestaCancelacion> {
  return pedir<PropuestaCancelacion>(`/polizas/${id}/cancelacion/propuesta`, { query: { fecha }, signal });
}

/** HU-045 D8: `POST /api/polizas/{id}/reactivar` (mismo permiso que cancelar). */
export type EntradaReactivacion = { fecha: string; observacion: string };

export function reactivarPoliza(id: number, entrada: EntradaReactivacion): Promise<PolizaDetalle> {
  return pedir<PolizaDetalle>(`/polizas/${id}/reactivar`, { metodo: 'POST', cuerpo: entrada });
}

/** HU-045: `POST /api/polizas/{id}/cancelar` (sólo con `polizas.cancelar`). */
export function cancelarPoliza(id: number, entrada: EntradaCancelacion): Promise<PolizaDetalle> {
  return pedir<PolizaDetalle>(`/polizas/${id}/cancelar`, { metodo: 'POST', cuerpo: entrada });
}

/** HU-045 D2: largo máximo de la observación (el backend lo valida igual). */
export const MAX_OBSERVACION_CANCELACION = 1000;


/** Fecha mínima permitida: el inicio de la vigencia o hoy, si la póliza aún no empieza. */
export function fechaMinimaDeCancelacion(inicio: string, hoy: string): string {
  return inicio < hoy ? inicio : hoy;
}

export function validarCancelacion(entrada: EntradaCancelacion, inicio: string, hoy: string): Record<string, string> {
  const errores: Record<string, string> = {};
  if (entrada.fecha === '') errores.fecha = 'Indica la fecha de cancelación';
  else if (entrada.fecha > hoy) errores.fecha = 'La fecha de cancelación no puede ser futura';
  else if (entrada.fecha < fechaMinimaDeCancelacion(inicio, hoy)) {
    errores.fecha = inicio > hoy
      ? 'La póliza aún no inicia: la fecha de cancelación debe ser hoy'
      : `La fecha de cancelación no puede ser anterior al inicio de la vigencia (${fechaDeDia(inicio)})`;
  }
  if (entrada.motivo_id === null) errores.motivo_id = 'Elige el motivo de la cancelación';
  if (entrada.observacion.trim() === '') errores.observacion = 'Escribe la observación del motivo de la cancelación';
  return errores;
}

/** HU-045: motivos activos marcados «Cancelación» (HU-006). */
export function motivosDeCancelacion(signal?: AbortSignal): Promise<{ id: number; nombre: string }[]> {
  return pedir<{ id: number; nombre: string }[]>('/parametros/motivos', {
    query: { accion: 'cancelacion', activo: true },
    signal,
  });
}

/** HU-044 D4: `PATCH /api/polizas/{id}/observaciones` (quien puede editar la póliza). */
export function editarObservaciones(id: number, observaciones: string): Promise<PolizaDetalle> {
  return pedir<PolizaDetalle>(`/polizas/${id}/observaciones`, {
    metodo: 'PATCH',
    cuerpo: { observaciones },
  });
}

export type EventoPoliza = {
  id: number;
  accion: string;
  resumen: string;
  usuario: string | null;
  fecha: string;
};

export function obtenerPoliza(id: number, signal?: AbortSignal): Promise<PolizaDetalle> {
  return pedir<PolizaDetalle>(`/polizas/${id}`, { signal });
}

export function actividadDePoliza(id: number, signal?: AbortSignal): Promise<EventoPoliza[]> {
  return pedir<EventoPoliza[]>(`/polizas/${id}/actividad`, { signal });
}

/** "19.00" → "19%"; "15.50" → "15,5%". */
export function porcentaje(valor: string): string {
  return `${new Intl.NumberFormat('es-CO', { maximumFractionDigits: 2 }).format(Number(valor))}%`;
}
