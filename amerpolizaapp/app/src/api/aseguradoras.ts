/** Llamadas de aseguradoras (HU-004). */

import { ApiError, pedir } from './client';

/** Los porcentajes viajan como texto decimal (`"19.00"`): nunca se pasan por `float`. */
export type Aseguradora = {
  id: number;
  nombre: string;
  nit: string;
  email: string;
  telefono: string;
  direccion: string;
  codigo_intermediario: string;
  cuenta_bancaria: string;
  link_pago: string;
  pct_iva: string;
  pct_retencion: string;
  pct_retencion_iva: string;
  pct_retencion_ica: string;
  activa: boolean;
  /** HU-035 D4: AMER descuenta su comisión al girarle las primas. */
  gira_neto: boolean;
  ramos: number;
  creado_en: string;
};

export type AseguradoraEntrada = Pick<
  Aseguradora,
  | 'nombre'
  | 'nit'
  | 'email'
  | 'telefono'
  | 'direccion'
  | 'codigo_intermediario'
  | 'cuenta_bancaria'
  | 'link_pago'
  | 'pct_iva'
  | 'pct_retencion'
  | 'pct_retencion_iva'
  | 'pct_retencion_ica'
>;

export const ASEGURADORA_VACIA: AseguradoraEntrada = {
  nombre: '',
  nit: '',
  email: '',
  telefono: '',
  direccion: '',
  codigo_intermediario: '',
  cuenta_bancaria: '',
  link_pago: '',
  pct_iva: '19.00',
  pct_retencion: '0.00',
  pct_retencion_iva: '0.00',
  pct_retencion_ica: '0.00',
};

export const MENSAJE_OBLIGATORIO = 'Este campo es obligatorio';

/** Los campos editables de una aseguradora, para precargar el formulario de edición. */
export function editablesDe(aseguradora: Aseguradora): AseguradoraEntrada {
  const editables = { ...ASEGURADORA_VACIA };
  for (const campo of Object.keys(ASEGURADORA_VACIA) as (keyof AseguradoraEntrada)[]) {
    editables[campo] = aseguradora[campo];
  }
  return editables;
}

/** CA-3: nombre y NIT se exigen antes de enviar; lo demás lo valida el API. */
export function validarObligatorios(valores: AseguradoraEntrada): Record<string, string> {
  const errores: Record<string, string> = {};
  for (const campo of ['nombre', 'nit'] as const) {
    if (valores[campo].trim() === '') errores[campo] = MENSAJE_OBLIGATORIO;
  }
  return errores;
}

export function listarAseguradoras(
  filtros: { q?: string; activa?: boolean } = {},
  signal?: AbortSignal,
): Promise<Aseguradora[]> {
  const q = filtros.q?.trim();
  return pedir<Aseguradora[]>('/aseguradoras', {
    query: { q: q === '' ? undefined : q, activa: filtros.activa },
    signal,
  });
}

export function obtenerAseguradora(id: number, signal?: AbortSignal): Promise<Aseguradora> {
  return pedir<Aseguradora>(`/aseguradoras/${id}`, { signal });
}

/** HU-035: la opción «Gira neto de comisión» viaja aparte de los campos de texto. */
export type AseguradoraEnvio = AseguradoraEntrada & { gira_neto?: boolean };

export function crearAseguradora(datos: AseguradoraEnvio): Promise<Aseguradora> {
  return pedir<Aseguradora>('/aseguradoras', { metodo: 'POST', cuerpo: datos });
}

export function actualizarAseguradora(id: number, datos: AseguradoraEnvio): Promise<Aseguradora> {
  return pedir<Aseguradora>(`/aseguradoras/${id}`, { metodo: 'PUT', cuerpo: datos });
}

export function cambiarEstadoAseguradora(id: number, activa: boolean): Promise<Aseguradora> {
  return pedir<Aseguradora>(`/aseguradoras/${id}/estado`, {
    metodo: 'PATCH',
    cuerpo: { activa },
  });
}

/**
 * Convierte un error del API en mensajes por campo, para pintarlos en el `.hint` de cada uno.
 *
 * - `409`/`422` con `campo` (reglas del servicio y validación del modelo): ese campo.
 * - `422` de esquema (Ninja) sin `campo`: cada `loc` del `detalle` con "Valor no válido".
 * Devuelve `{}` si el error no es de un campo concreto (403, 404, red…).
 */
export function erroresPorCampo(error: unknown): Record<string, string> {
  if (!(error instanceof ApiError)) return {};
  if (error.campo) return { [error.campo]: error.message };
  if (error.estado !== 422 || error.detalle === null) return {};
  const errores: Record<string, string> = {};
  for (const item of error.detalle) {
    const campo = item.loc?.[item.loc.length - 1];
    if (typeof campo !== 'string' || campo === 'body' || campo === 'data') continue;
    if (!(campo in errores)) errores[campo] = 'Valor no válido';
  }
  return errores;
}
