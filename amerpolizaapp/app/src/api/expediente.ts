/** Llamadas del expediente de la póliza (E9): anexos, archivos, cobros, siniestros e historial. */

import { ApiError, pedir } from './client';
import type { MotivoPoliza } from './parametros';

/** "2026-06-15" → "15/06/2026" sin pasar por la zona horaria del navegador. */
export function fechaIso(iso: string): string {
  const [anio, mes, dia] = iso.slice(0, 10).split('-');
  return anio && mes && dia ? `${dia}/${mes}/${anio}` : '';
}

/** Hoy en formato ISO (`YYYY-MM-DD`) en la hora local del navegador. */
export function hoyIso(hoy: Date = new Date()): string {
  const mes = String(hoy.getMonth() + 1).padStart(2, '0');
  const dia = String(hoy.getDate()).padStart(2, '0');
  return `${hoy.getFullYear()}-${mes}-${dia}`;
}

/** "1.200.000" o "$ 1.200.000,50" → "1200000.50"; vacío → `null` (sin valor). */
export function montoDeEntrada(texto: string): string | null {
  const limpio = texto.replace(/[$\s.]/g, '').replace(',', '.');
  return limpio === '' ? null : limpio;
}

export type ErroresFormulario = { campos: Record<string, string>; general: string | null };

export const SIN_ERRORES: ErroresFormulario = { campos: {}, general: null };

/** Un 422/409 con `campo` va junto al campo; el resto, arriba del formulario. */
export function erroresDe(fallo: unknown): ErroresFormulario {
  if (fallo instanceof ApiError && fallo.campo) {
    return { campos: { [fallo.campo]: fallo.message }, general: null };
  }
  const mensaje = fallo instanceof Error ? fallo.message : 'No se pudo completar la operación';
  return { campos: {}, general: mensaje };
}

/** ¿Admite la póliza la acción? y, si no, por qué (lo calcula el backend). */
export type Disponibilidad = { disponible: boolean; motivo: string };

// --- HU-027: anexos ------------------------------------------------------------------------

export type ValoresAnexo = {
  prima_neta: string;
  valor_iva: string;
  prima_total: string;
  total_pagar: string;
  valor_asegurado: string;
};

export type Anexo = {
  id: number;
  numero: number;
  motivo_id: number;
  motivo: string;
  fecha: string;
  descripcion: string;
  cambia_valores: boolean;
  anterior: ValoresAnexo | null;
  nueva: ValoresAnexo | null;
  creado_por: string | null;
  creado_en: string;
};

export type EntradaAnexo = {
  motivo_id: number | null;
  fecha: string;
  descripcion: string;
  /** `null` = sin cambio. */
  prima_neta: string | null;
  valor_asegurado: string | null;
};

export function listarAnexos(polizaId: number, signal?: AbortSignal): Promise<Anexo[]> {
  return pedir<Anexo[]>(`/polizas/${polizaId}/anexos`, { signal });
}

export function registrarAnexo(polizaId: number, entrada: EntradaAnexo): Promise<Anexo> {
  return pedir<Anexo>(`/polizas/${polizaId}/anexos`, { metodo: 'POST', cuerpo: entrada });
}

/** CA-2: sólo los motivos activos con la marca "Creación de anexo". */
export function motivosDeAnexo(signal?: AbortSignal): Promise<MotivoPoliza[]> {
  return pedir<MotivoPoliza[]>('/parametros/motivos', {
    query: { accion: 'anexo', activo: true },
    signal,
  });
}
