/**
 * HU-056 — editar una póliza emitida: tipos, carga (`GET /polizas/{id}/edicion`), validación y
 * cuerpo del `PATCH /polizas/{id}` (sólo los campos que cambian, design D1).
 */

import { pedir } from './client';
import { MENSAJE_EXPEDICION_OBLIGATORIA, MENSAJE_FIN, MENSAJE_OBLIGATORIO, MENSAJE_PRIMA, soloDigitos, porcentajeDe } from './emision';
import { errorDiaPago, type FormaPago, type Periodicidad } from './expediente';
import type { PolizaDetalle } from './polizas';

export type ValoresEdicion = {
  tipo: 'Individual' | 'Colectiva' | 'Agrupadora';
  numero: string;
  cliente_id: number;
  asegurado_id: number | null;
  relacion_asegurado: string;
  aseguradora_id: number;
  ramo_id: number;
  tipo_colectivo: string;
  numero_asegurados: number | null;
  criterio_agrupacion: string;
  polizas_a_agrupar: number | null;
  riesgo: string;
  renovable: boolean;
  beneficiario_oneroso_nombre: string;
  beneficiario_oneroso_documento: string;
  beneficiario_en_remision: boolean;
  vendedor_id: number | null;
  observaciones: string;
  fecha_expedicion: string | null;
  fecha_inicio: string;
  fecha_fin: string;
  periodicidad: Periodicidad | null;
  /** HU-059: plan de pago. */
  forma_pago: FormaPago | null;
  numero_cuotas: number | null;
  dia_pago: number | null;
  /** La prima neta inicial (sin anexos, HU-054). */
  prima_neta: string;
  gastos_expedicion: string;
  pct_iva: string;
  pct_comision: string | null;
  valor_asegurado: string;
};

export type ParteEdicion = { id: number; nombre: string; documento: string };

/** D6: por grupo, el motivo por el que no se puede cambiar (vacío = se puede). */
export type BloqueosEdicion = {
  dinero: string;
  vigencia: string;
  periodicidad: string;
  aseguradora: string;
  ramo: string;
  asegurados: string;
};

export type EdicionPoliza = {
  poliza_id: number;
  estado: string;
  valores: ValoresEdicion;
  cliente: ParteEdicion;
  asegurado: ParteEdicion | null;
  vendedor: string | null;
  anexos: { cantidad: number; prima_neta: string };
  riesgos_activos: number;
  ve_comision: boolean;
  opciones: {
    aseguradoras: { id: number; nombre: string; activa: boolean }[];
    ramos: { id: number; nombre: string; activo: boolean; aseguradoras: number[]; admite_beneficiario: boolean }[];
    vendedores: { id: number; nombre: string; sede: string | null; activo: boolean }[];
    relaciones: string[];
  };
  bloqueos: BloqueosEdicion;
};

export const MISMA_PERSONA = 'Tomador y asegurado';

export function obtenerEdicion(id: number, signal?: AbortSignal): Promise<EdicionPoliza> {
  return pedir<EdicionPoliza>(`/polizas/${id}/edicion`, { signal });
}

export function editarPoliza(id: number, cuerpo: Record<string, unknown>): Promise<PolizaDetalle> {
  return pedir<PolizaDetalle>(`/polizas/${id}`, { metodo: 'PATCH', cuerpo });
}

/** Lo que se edita en la pantalla. Todo en texto, tal como lo escribe la persona. */
export type FormularioEdicion = {
  numero: string;
  cliente_id: number | null;
  cliente_nombre: string;
  asegurado_id: number | null;
  asegurado_nombre: string;
  relacion_asegurado: string;
  aseguradora_id: number | null;
  ramo_id: number | null;
  tipo_colectivo: string;
  numero_asegurados: string;
  criterio_agrupacion: string;
  polizas_a_agrupar: string;
  riesgo: string;
  renovable: boolean;
  beneficiario_oneroso_nombre: string;
  beneficiario_oneroso_documento: string;
  beneficiario_en_remision: boolean;
  vendedor_id: number | null;
  observaciones: string;
  fecha_expedicion: string;
  fecha_inicio: string;
  fecha_fin: string;
  periodicidad: Periodicidad | '';
  /** HU-059: forma de pago; '' sólo si la póliza no la tiene. */
  forma_pago: FormaPago | '';
  /** '' = el número que da la vigencia. */
  numero_cuotas: string;
  /** '' = 30 días después del inicio del periodo. */
  dia_pago: string;
  /** Pesos, sólo dígitos. */
  prima_neta: string;
  gastos_expedicion: string;
  valor_asegurado: string;
  pct_iva: string;
  pct_comision: string;
};

export type CampoEdicion = keyof FormularioEdicion;

/** "1000000.00" → "1000000" (pesos enteros para el campo). */
const pesosDe = (valor: string | null) => (valor === null || valor === '' ? '' : String(Math.round(Number(valor))));
/** "19.00" → "19". */
const pctDe = (valor: string | null) => (valor === null || valor === '' ? '' : String(Number(valor)));
const conteoDe = (valor: number | null) => (valor === null ? '' : String(valor));

export function formularioDeEdicion(e: EdicionPoliza): FormularioEdicion {
  const v = e.valores;
  return {
    numero: v.numero,
    cliente_id: v.cliente_id,
    cliente_nombre: e.cliente.nombre,
    asegurado_id: v.asegurado_id,
    asegurado_nombre: e.asegurado?.nombre ?? '',
    relacion_asegurado: v.relacion_asegurado || MISMA_PERSONA,
    aseguradora_id: v.aseguradora_id,
    ramo_id: v.ramo_id,
    tipo_colectivo: v.tipo_colectivo,
    numero_asegurados: conteoDe(v.numero_asegurados),
    criterio_agrupacion: v.criterio_agrupacion,
    polizas_a_agrupar: conteoDe(v.polizas_a_agrupar),
    riesgo: v.riesgo,
    renovable: v.renovable,
    beneficiario_oneroso_nombre: v.beneficiario_oneroso_nombre,
    beneficiario_oneroso_documento: v.beneficiario_oneroso_documento,
    beneficiario_en_remision: v.beneficiario_en_remision,
    vendedor_id: v.vendedor_id,
    observaciones: v.observaciones,
    fecha_expedicion: v.fecha_expedicion ?? '',
    fecha_inicio: v.fecha_inicio,
    fecha_fin: v.fecha_fin,
    periodicidad: v.periodicidad ?? '',
    forma_pago: v.forma_pago ?? '',
    numero_cuotas: conteoDe(v.numero_cuotas ?? null),
    dia_pago: conteoDe(v.dia_pago ?? null),
    prima_neta: pesosDe(v.prima_neta),
    gastos_expedicion: pesosDe(v.gastos_expedicion),
    valor_asegurado: pesosDe(v.valor_asegurado),
    pct_iva: pctDe(v.pct_iva),
    pct_comision: pctDe(v.pct_comision),
  };
}

/** El valor de un campo tal como lo espera el API. */
function valorApi(campo: CampoEdicion, f: FormularioEdicion): unknown {
  const valor = f[campo];
  switch (campo) {
    case 'numero_asegurados':
    case 'polizas_a_agrupar':
      return f[campo].trim() === '' ? null : Number(soloDigitos(f[campo]));
    case 'pct_iva':
    case 'pct_comision':
      return porcentajeDe(f[campo]);
    case 'prima_neta':
    case 'gastos_expedicion':
    case 'valor_asegurado':
      return f[campo] === '' ? null : f[campo];
    case 'fecha_expedicion':
      return f.fecha_expedicion === '' ? null : f.fecha_expedicion;
    case 'periodicidad':
      return f.periodicidad === '' ? null : f.periodicidad;
    case 'forma_pago':
      return f.forma_pago === '' ? null : f.forma_pago;
    // HU-059: con Contado no hay número de cuotas ni día de pago.
    case 'numero_cuotas':
    case 'dia_pago':
      return f.forma_pago === 'Contado' || f[campo].trim() === '' ? null : Number(soloDigitos(f[campo]));
    case 'asegurado_id':
      return f.relacion_asegurado === MISMA_PERSONA ? null : f.asegurado_id;
    default:
      return typeof valor === 'string' ? valor.trim() : valor;
  }
}

/** Campos que viajan al API (los nombres visibles no). */
const CAMPOS_API: readonly CampoEdicion[] = [
  'numero',
  'cliente_id',
  'asegurado_id',
  'relacion_asegurado',
  'aseguradora_id',
  'ramo_id',
  'tipo_colectivo',
  'numero_asegurados',
  'criterio_agrupacion',
  'polizas_a_agrupar',
  'riesgo',
  'renovable',
  'beneficiario_oneroso_nombre',
  'beneficiario_oneroso_documento',
  'beneficiario_en_remision',
  'vendedor_id',
  'observaciones',
  'fecha_expedicion',
  'fecha_inicio',
  'fecha_fin',
  'periodicidad',
  'forma_pago',
  'numero_cuotas',
  'dia_pago',
  'prima_neta',
  'gastos_expedicion',
  'valor_asegurado',
  'pct_iva',
  'pct_comision',
];

/** D1: el cuerpo del PATCH con sólo lo que cambió respecto de `original`. */
export function cuerpoDeEdicion(f: FormularioEdicion, original: FormularioEdicion): Record<string, unknown> {
  const cuerpo: Record<string, unknown> = {};
  for (const campo of CAMPOS_API) {
    const nuevo = valorApi(campo, f);
    if (nuevo !== valorApi(campo, original)) cuerpo[campo] = nuevo;
  }
  return cuerpo;
}

/** Las validaciones de la emisión (HU-014), sólo sobre lo que cambió; el backend valida igual. */
export function validarEdicion(
  f: FormularioEdicion,
  original: FormularioEdicion,
  tipo: ValoresEdicion['tipo'],
): Partial<Record<CampoEdicion, string>> {
  const cambio = cuerpoDeEdicion(f, original);
  const cambiado = (campo: CampoEdicion) => campo in cambio;
  const vacio = (texto: string) => texto.trim() === '';
  const e: Partial<Record<CampoEdicion, string>> = {};
  if (cambiado('numero') && vacio(f.numero)) e.numero = MENSAJE_OBLIGATORIO;
  if (cambiado('cliente_id') && f.cliente_id === null) e.cliente_id = MENSAJE_OBLIGATORIO;
  if (f.relacion_asegurado !== MISMA_PERSONA && f.asegurado_id === null && (cambiado('relacion_asegurado') || cambiado('asegurado_id'))) {
    e.asegurado_id = MENSAJE_OBLIGATORIO;
  }
  if (cambiado('aseguradora_id') && f.aseguradora_id === null) e.aseguradora_id = MENSAJE_OBLIGATORIO;
  if ((cambiado('ramo_id') || cambiado('aseguradora_id')) && f.ramo_id === null) e.ramo_id = MENSAJE_OBLIGATORIO;
  if (cambiado('vendedor_id') && f.vendedor_id === null) e.vendedor_id = MENSAJE_OBLIGATORIO;
  if (cambiado('fecha_inicio') && vacio(f.fecha_inicio)) e.fecha_inicio = MENSAJE_OBLIGATORIO;
  if (cambiado('fecha_fin') && vacio(f.fecha_fin)) e.fecha_fin = MENSAJE_OBLIGATORIO;
  // HU-051: la expedición es obligatoria y puede ser posterior al inicio.
  if (cambiado('fecha_expedicion') && vacio(f.fecha_expedicion)) e.fecha_expedicion = MENSAJE_EXPEDICION_OBLIGATORIA;
  if ((cambiado('fecha_inicio') || cambiado('fecha_fin')) && !e.fecha_inicio && !e.fecha_fin && f.fecha_fin <= f.fecha_inicio) {
    e.fecha_fin = MENSAJE_FIN;
  }
  if (cambiado('prima_neta')) {
    if (vacio(f.prima_neta)) e.prima_neta = MENSAJE_OBLIGATORIO;
    else if (Number(f.prima_neta) <= 0) e.prima_neta = MENSAJE_PRIMA;
  }
  if (cambiado('dia_pago')) {
    const dia = errorDiaPago(f.dia_pago);
    if (dia) e.dia_pago = dia;
  }
  if (tipo === 'Individual' && cambiado('riesgo') && vacio(f.riesgo)) e.riesgo = MENSAJE_OBLIGATORIO;
  if (tipo === 'Colectiva' && cambiado('tipo_colectivo') && vacio(f.tipo_colectivo)) e.tipo_colectivo = MENSAJE_OBLIGATORIO;
  if (tipo === 'Agrupadora' && cambiado('criterio_agrupacion') && vacio(f.criterio_agrupacion)) {
    e.criterio_agrupacion = MENSAJE_OBLIGATORIO;
  }
  return e;
}

/** D6: los motivos distintos de los bloqueos, para el aviso de arriba. */
export function motivosDeBloqueo(b: BloqueosEdicion): string[] {
  return [...new Set(Object.values(b).filter((m) => m !== ''))];
}
