/** HU-032 — documentos de la póliza: tipos, obligatorios por ramo principal y pendientes. */

import { pedir } from './client';

export type TipoDocumentoPoliza = 'poliza' | 'tarjeta_propiedad' | 'cedula' | 'contrato' | 'otro';
/** Los que un ramo principal puede exigir (design D1). */
export type DocumentoExigible = Exclude<TipoDocumentoPoliza, 'otro'>;

/** D1: lista fija; el backend rechaza cualquier otro valor. */
export const TIPOS_DOCUMENTO_POLIZA: readonly { valor: TipoDocumentoPoliza; etiqueta: string }[] = [
  { valor: 'poliza', etiqueta: 'Póliza' },
  { valor: 'tarjeta_propiedad', etiqueta: 'Tarjeta de propiedad' },
  { valor: 'cedula', etiqueta: 'Cédula' },
  // HU-044 D1: exigible por la línea; si no lo exige, se adjunta como documento adicional.
  { valor: 'contrato', etiqueta: 'Contrato' },
  { valor: 'otro', etiqueta: 'Otro' },
];

export const DOCUMENTOS_EXIGIBLES = TIPOS_DOCUMENTO_POLIZA.filter(
  (t): t is { valor: DocumentoExigible; etiqueta: string } => t.valor !== 'otro',
);

export function etiquetaDocumento(tipo: string): string {
  return TIPOS_DOCUMENTO_POLIZA.find((t) => t.valor === tipo)?.etiqueta ?? tipo;
}

export type DocumentoPoliza = { tipo: DocumentoExigible; etiqueta: string };

/** De dónde se cumple un documento obligatorio al emitir (D4). */
/** HU-057: `otra_poliza` = la cédula ya está en otra póliza del mismo tomador. */
export type OrigenDocumento = 'cargar' | 'cliente' | 'poliza_anterior' | 'otra_poliza';
export type DocumentoRequerido = DocumentoPoliza & { origen: OrigenDocumento };

/** Campo del multipart y de los errores del API: `documento_<tipo>`. */
export const campoDocumento = (tipo: DocumentoExigible) => `documento_${tipo}`;

/** `GET /api/polizas/documentos-requeridos?ramo=&cliente=&origen=`. */
export function documentosRequeridos(
  filtros: { ramo: number; cliente?: number | null; origen?: number | null; tipo?: string | null },
  signal?: AbortSignal,
): Promise<DocumentoRequerido[]> {
  return pedir<DocumentoRequerido[]>('/polizas/documentos-requeridos', {
    query: {
      ramo: filtros.ramo,
      cliente: filtros.cliente ?? undefined,
      origen: filtros.origen ?? undefined,
      // HU-050: en la Colectiva la tarjeta de propiedad va por riesgo.
      tipo: filtros.tipo ?? undefined,
    },
    signal,
  });
}

/** "Póliza, Tarjeta de propiedad y Cédula". */
export function listaLegible(documentos: readonly { etiqueta: string }[]): string {
  const nombres = documentos.map((d) => d.etiqueta);
  if (nombres.length <= 1) return nombres.join('');
  return `${nombres.slice(0, -1).join(', ')} y ${nombres[nombres.length - 1]}`;
}

/** Lo que falta por cargar: los obligatorios que no se cumplen de otra forma y no tienen archivo. */
export function documentosFaltantes(
  requeridos: readonly DocumentoRequerido[],
  archivos: Partial<Record<DocumentoExigible, File | null>>,
): DocumentoRequerido[] {
  return requeridos.filter((d) => d.origen === 'cargar' && !archivos[d.tipo]);
}

/**
 * HU-044 D1: documentos que el paso 4 ofrece como adicionales (opcionales): hoy, el Contrato,
 * salvo que la línea ya lo exija.
 */
export const DOCUMENTOS_ADICIONALES: readonly DocumentoExigible[] = ['contrato'];

export function documentosAdicionales(requeridos: readonly DocumentoRequerido[]): DocumentoRequerido[] {
  return DOCUMENTOS_ADICIONALES.filter((tipo) => !requeridos.some((d) => d.tipo === tipo)).map((tipo) => ({
    tipo,
    etiqueta: etiquetaDocumento(tipo),
    origen: 'cargar' as const,
  }));
}

/** Marca o desmarca un documento obligatorio, conservando el orden de la lista fija. */
export function alternarDocumento(actuales: readonly DocumentoExigible[], tipo: DocumentoExigible): DocumentoExigible[] {
  const elegidos = actuales.includes(tipo) ? actuales.filter((t) => t !== tipo) : [...actuales, tipo];
  return DOCUMENTOS_EXIGIBLES.map((d) => d.valor).filter((t) => elegidos.includes(t));
}
