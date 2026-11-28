/** Llamadas del expediente de la póliza (E9): anexos, archivos, cobros, siniestros e historial. */

import { ApiError, pedir, URL_API } from './client';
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

// --- HU-028: archivos ----------------------------------------------------------------------

export type ArchivoPoliza = {
  id: number;
  nombre: string;
  tamano: number;
  tipo_contenido: string;
  subido_por: string | null;
  subido_en: string;
};

/** RN-1: 10 MB. El backend vuelve a validar (formato por contenido incluido). */
export const TAMANO_MAXIMO_ARCHIVO = 10 * 1024 * 1024;
export const FORMATOS_ARCHIVO = {
  extensiones: ['.pdf', '.jpg', '.jpeg', '.png'],
  accept: '.pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png',
  texto: 'PDF, JPG o PNG',
} as const;

/** 2048 → "2 KB"; 1572864 → "1,5 MB". */
export function tamanoLegible(bytes: number): string {
  const formato = (n: number) => new Intl.NumberFormat('es-CO', { maximumFractionDigits: 1 }).format(n);
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${formato(bytes / 1024)} KB`;
  return `${formato(bytes / (1024 * 1024))} MB`;
}

/** Aviso inmediato antes de subir (CA-2, CA-3); `null` si parece válido. */
export function validarArchivo(archivo: { name: string; size: number }): string | null {
  const nombre = archivo.name.toLowerCase();
  if (!FORMATOS_ARCHIVO.extensiones.some((ext) => nombre.endsWith(ext))) {
    return `Formato no permitido. Los formatos válidos son ${FORMATOS_ARCHIVO.texto}`;
  }
  if (archivo.size > TAMANO_MAXIMO_ARCHIVO) {
    return `El archivo supera el tamaño máximo de ${tamanoLegible(TAMANO_MAXIMO_ARCHIVO)}`;
  }
  if (archivo.size === 0) return 'El archivo está vacío';
  return null;
}

export function listarArchivos(polizaId: number, signal?: AbortSignal): Promise<ArchivoPoliza[]> {
  return pedir<ArchivoPoliza[]>(`/polizas/${polizaId}/archivos`, { signal });
}

export function subirArchivo(polizaId: number, archivo: File): Promise<ArchivoPoliza> {
  const formulario = new FormData();
  formulario.append('archivo', archivo);
  return pedir<ArchivoPoliza>(`/polizas/${polizaId}/archivos`, { metodo: 'POST', cuerpo: formulario });
}

export function eliminarArchivo(id: number): Promise<void> {
  return pedir<void>(`/archivos/${id}`, { metodo: 'DELETE' });
}

/** CA-4: el endpoint autenticado de descarga (la cookie de sesión viaja en el mismo origen). */
export function urlDescarga(id: number): string {
  return `${URL_API}/archivos/${id}/descarga`;
}
