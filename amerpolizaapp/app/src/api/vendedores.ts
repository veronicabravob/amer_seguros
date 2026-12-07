/** Llamadas de la gestión de vendedores (HU-017). */

import { pedir } from './client';

export const TIPOS_PERSONA = ['Natural', 'Jurídica'] as const;
export type TipoPersona = (typeof TIPOS_PERSONA)[number];

export const TIPOS_DOCUMENTO = [
  { valor: 'C.C.', texto: 'Cédula de ciudadanía' },
  { valor: 'C.E.', texto: 'Cédula de extranjería' },
  { valor: 'NIT', texto: 'NIT' },
  { valor: 'Pasaporte', texto: 'Pasaporte' },
] as const;
export type TipoDocumento = (typeof TIPOS_DOCUMENTO)[number]['valor'];

/** Base de cálculo de la comisión del vendedor (CA-4, design D4). */
export const BASES_COMISION = [
  { valor: 'prima_neta', texto: 'Prima neta' },
  { valor: 'agencia_con_deducciones', texto: 'Comisión agencia con deducciones' },
  { valor: 'agencia_sin_deducciones', texto: 'Comisión agencia sin deducciones' },
] as const;
export type BaseComision = (typeof BASES_COMISION)[number]['valor'];

export type ComisionAnual = { anio: number; pct: string };

/** Un vendedor tal como lo devuelve el API. Porcentajes en texto decimal ("10.00"). */
export type VendedorApi = {
  id: number;
  nombre: string;
  tipo_persona: TipoPersona;
  tipo_documento: TipoDocumento;
  documento: string;
  celular: string;
  correo: string;
  cuenta_bancaria: string;
  sede_id: number;
  sede: string;
  usuario_id: number | null;
  usuario: string | null;
  /** HU-049 D5: el esquema de comisión llega en `null` sin `comisiones.ver`. */
  pct_comision: string | null;
  base_comision: BaseComision | null;
  base_comision_texto: string | null;
  pct_iva: string;
  pct_retencion: string;
  pct_retencion_ica: string;
  es_agencia: boolean;
  comisiones_por_anio: boolean | null;
  comisiones_anuales: ComisionAnual[] | null;
  activo: boolean;
  creado_en: string;
};

export type ListaVendedores = {
  resultados: VendedorApi[];
  conteos: { activos: number; inactivos: number };
};

/** Lo que captura el formulario: todo en texto, como sale de los campos. */
export type VendedorFormulario = {
  nombre: string;
  tipo_persona: TipoPersona;
  tipo_documento: TipoDocumento;
  documento: string;
  celular: string;
  correo: string;
  cuenta_bancaria: string;
  sede_id: string;
  pct_comision: string;
  base_comision: BaseComision;
  pct_iva: string;
  pct_retencion: string;
  pct_retencion_ica: string;
  es_agencia: boolean;
  comisiones_por_anio: boolean;
  comisiones_anuales: { anio: string; pct: string }[];
  activo: boolean;
  /** Se conserva al editar (el enlace con la cuenta no se edita en esta pantalla). */
  usuario_id: number | null;
};

export const VENDEDOR_VACIO: VendedorFormulario = {
  nombre: '',
  tipo_persona: 'Natural',
  tipo_documento: 'C.C.',
  documento: '',
  celular: '',
  correo: '',
  cuenta_bancaria: '',
  sede_id: '',
  pct_comision: '',
  base_comision: 'prima_neta',
  pct_iva: '19.00',
  pct_retencion: '0.00',
  pct_retencion_ica: '0.00',
  es_agencia: false,
  comisiones_por_anio: false,
  comisiones_anuales: [],
  activo: true,
  usuario_id: null,
};

export const MENSAJE_OBLIGATORIO = 'Este campo es obligatorio';
export const MENSAJE_PORCENTAJE = 'El porcentaje debe estar entre 0 y 100';
export const MENSAJE_SIN_ANIOS = 'Define el porcentaje de al menos un año';
export const MENSAJE_ANIO = 'El año debe ser 1 o mayor';
export const MENSAJE_ANIO_REPETIDO = 'Cada año se define una sola vez';

const PORCENTAJES = ['pct_comision', 'pct_iva', 'pct_retencion', 'pct_retencion_ica'] as const;

/** "19,5" → "19.5". */
export function decimal(texto: string): string {
  return texto.trim().replace(',', '.');
}

function porcentajeValido(texto: string): boolean {
  const limpio = decimal(texto);
  if (!/^\d{1,3}(\.\d{1,2})?$/.test(limpio)) return false;
  const n = Number(limpio);
  return n >= 0 && n <= 100;
}

/**
 * CA-3 en la pantalla: la persona jurídica se identifica con NIT y la natural no; "Es agencia" sólo
 * para jurídica. Devuelve el formulario coherente después de cambiar el tipo de persona.
 */
export function conTipoPersona(f: VendedorFormulario, tipo: TipoPersona): VendedorFormulario {
  if (tipo === 'Jurídica') return { ...f, tipo_persona: tipo, tipo_documento: 'NIT' };
  return {
    ...f,
    tipo_persona: tipo,
    tipo_documento: f.tipo_documento === 'NIT' ? 'C.C.' : f.tipo_documento,
    es_agencia: false,
  };
}

/**
 * Validación previa al envío (RN-1, RN-3 y CA-5). El NIT y la unicidad los decide el API.
 * HU-049 D5: sin `comisiones.ver` (`veComisiones = false`) el esquema de comisión no se valida.
 */
export function validarVendedor(f: VendedorFormulario, veComisiones = true): Record<string, string> {
  const errores: Record<string, string> = {};
  const obligatorios = ['nombre', 'documento', 'sede_id', ...(veComisiones ? ['pct_comision'] : [])] as const;
  for (const campo of obligatorios as readonly ('nombre' | 'documento' | 'sede_id' | 'pct_comision')[]) {
    if (f[campo].trim() === '') errores[campo] = MENSAJE_OBLIGATORIO;
  }
  for (const campo of PORCENTAJES) {
    if (!veComisiones && campo === 'pct_comision') continue;
    if (!errores[campo] && f[campo].trim() !== '' && !porcentajeValido(f[campo])) {
      errores[campo] = MENSAJE_PORCENTAJE;
    }
  }
  if (veComisiones && f.comisiones_por_anio) {
    if (f.comisiones_anuales.length === 0) errores.comisiones_anuales = MENSAJE_SIN_ANIOS;
    const vistos = new Set<number>();
    f.comisiones_anuales.forEach((fila, i) => {
      const anio = Number(fila.anio);
      if (!Number.isInteger(anio) || anio < 1) errores[`anio-${i}`] = MENSAJE_ANIO;
      else if (vistos.has(anio)) errores[`anio-${i}`] = MENSAJE_ANIO_REPETIDO;
      vistos.add(anio);
      if (!porcentajeValido(fila.pct)) errores[`pct-${i}`] = MENSAJE_PORCENTAJE;
    });
  }
  return errores;
}

export function formularioDe(v: VendedorApi): VendedorFormulario {
  return {
    nombre: v.nombre,
    tipo_persona: v.tipo_persona,
    tipo_documento: v.tipo_documento,
    documento: v.documento,
    celular: v.celular,
    correo: v.correo,
    cuenta_bancaria: v.cuenta_bancaria,
    sede_id: String(v.sede_id),
    pct_comision: v.pct_comision ?? '',
    base_comision: v.base_comision ?? 'prima_neta',
    pct_iva: v.pct_iva,
    pct_retencion: v.pct_retencion,
    pct_retencion_ica: v.pct_retencion_ica,
    es_agencia: v.es_agencia,
    comisiones_por_anio: v.comisiones_por_anio ?? false,
    comisiones_anuales: (v.comisiones_anuales ?? []).map((c) => ({ anio: String(c.anio), pct: c.pct })),
    activo: v.activo,
    usuario_id: v.usuario_id,
  };
}

/**
 * Cuerpo para el API. HU-049 D5: sin `comisiones.ver` no se envía el esquema de comisión; el API
 * conserva el guardado (o pone 0 % sobre la prima neta en un vendedor nuevo).
 */
export function cuerpoDe(f: VendedorFormulario, veComisiones = true) {
  const cuerpo = {
    nombre: f.nombre.trim(),
    tipo_persona: f.tipo_persona,
    tipo_documento: f.tipo_documento,
    documento: f.documento.trim(),
    celular: f.celular.trim(),
    correo: f.correo.trim(),
    cuenta_bancaria: f.cuenta_bancaria.trim(),
    sede_id: f.sede_id === '' ? null : Number(f.sede_id),
    usuario_id: f.usuario_id,
    pct_comision: decimal(f.pct_comision),
    base_comision: f.base_comision,
    pct_iva: decimal(f.pct_iva || '0'),
    pct_retencion: decimal(f.pct_retencion || '0'),
    pct_retencion_ica: decimal(f.pct_retencion_ica || '0'),
    es_agencia: f.tipo_persona === 'Jurídica' && f.es_agencia,
    comisiones_por_anio: f.comisiones_por_anio,
    comisiones_anuales: f.comisiones_por_anio
      ? f.comisiones_anuales.map((c) => ({ anio: Number(c.anio), pct: decimal(c.pct) }))
      : [],
    activo: f.activo,
  };
  if (veComisiones) return cuerpo;
  const sinEsquema: Partial<typeof cuerpo> = { ...cuerpo };
  for (const campo of CAMPOS_COMISION) delete sinEsquema[campo];
  return sinEsquema;
}

/** HU-049 D5: el esquema de comisión, que sólo envía quien tiene `comisiones.ver`. */
const CAMPOS_COMISION = ['pct_comision', 'base_comision', 'comisiones_por_anio', 'comisiones_anuales'] as const;

/** "10.00" → "10%"; "12.50" → "12,5%". */
export function pct(valor: string): string {
  return `${new Intl.NumberFormat('es-CO', { maximumFractionDigits: 2 }).format(Number(valor))}%`;
}

export function listarVendedores(
  filtros: { q?: string; activo?: boolean } = {},
  signal?: AbortSignal,
): Promise<ListaVendedores> {
  const q = filtros.q?.trim();
  return pedir<ListaVendedores>('/vendedores', {
    query: { q: q === '' ? undefined : q, activo: filtros.activo },
    signal,
  });
}

export function obtenerVendedor(id: number, signal?: AbortSignal): Promise<VendedorApi> {
  return pedir<VendedorApi>(`/vendedores/${id}`, { signal });
}

export function crearVendedor(f: VendedorFormulario, veComisiones = true): Promise<VendedorApi> {
  return pedir<VendedorApi>('/vendedores', { metodo: 'POST', cuerpo: cuerpoDe(f, veComisiones) });
}

export function editarVendedor(id: number, f: VendedorFormulario, veComisiones = true): Promise<VendedorApi> {
  return pedir<VendedorApi>(`/vendedores/${id}`, { metodo: 'PUT', cuerpo: cuerpoDe(f, veComisiones) });
}

export function cambiarEstadoVendedor(id: number, activo: boolean): Promise<VendedorApi> {
  return pedir<VendedorApi>(`/vendedores/${id}/estado`, { metodo: 'PATCH', cuerpo: { activo } });
}
