/** Llamadas del expediente de la póliza (E9): anexos, archivos, cobros, siniestros e historial. */

import { ApiError, pedir, URL_API } from './client';
import { pesos } from '../data/helpers';
import type { EstadoSiniestro, MotivoPoliza } from './parametros';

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
  /** HU-032 D1: Póliza, Tarjeta de propiedad, Cédula u Otro; `null` en los anteriores. */
  tipo_documento: string | null;
  tipo_documento_texto: string | null;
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

/** Multipart con `archivo` y, si se eligió, `tipo_documento` (HU-032). */
export function subirArchivo(polizaId: number, archivo: File, tipoDocumento = ''): Promise<ArchivoPoliza> {
  const formulario = new FormData();
  formulario.append('archivo', archivo);
  if (tipoDocumento !== '') formulario.append('tipo_documento', tipoDocumento);
  return pedir<ArchivoPoliza>(`/polizas/${polizaId}/archivos`, { metodo: 'POST', cuerpo: formulario });
}

export function eliminarArchivo(id: number): Promise<void> {
  return pedir<void>(`/archivos/${id}`, { metodo: 'DELETE' });
}

/** CA-4: el endpoint autenticado de descarga (la cookie de sesión viaja en el mismo origen). */
export function urlDescarga(id: number): string {
  return `${URL_API}/archivos/${id}/descarga`;
}

// --- HU-029: bitácora de cobro -------------------------------------------------------------

export type EstadoCobro = 'Pagada' | 'Pago comprometido' | 'En mora' | 'Pendiente';

export type GestionCobro = {
  id: number;
  canal: string;
  canal_texto: string;
  resultado: string;
  resultado_texto: string;
  observacion: string;
  fecha_compromiso: string | null;
  proximo_contacto: string | null;
  registrado_por: string | null;
  registrado_en: string;
};

export type PagoCobro = {
  id: number;
  valor: string;
  fecha: string;
  referencia: string;
  registrado_por: string | null;
  registrado_en: string;
};

export type BitacoraCobro = {
  estado: EstadoCobro;
  total_pagar: string;
  pagado: string;
  saldo: string;
  fecha_compromiso: string | null;
  proximo_contacto: string | null;
  /** CA-5: el próximo contacto ya llegó y hay saldo. */
  pendiente: boolean;
  puede_registrar: boolean;
  gestiones: GestionCobro[];
  pagos: PagoCobro[];
};

export type EntradaGestion = {
  canal: string;
  resultado: string;
  observacion: string;
  fecha_compromiso: string | null;
  proximo_contacto: string | null;
};

/** RN-1. */
export const CANALES_COBRO = [
  { valor: 'llamada', texto: 'Llamada' },
  { valor: 'whatsapp', texto: 'WhatsApp' },
  { valor: 'correo', texto: 'Correo' },
  { valor: 'visita', texto: 'Visita' },
] as const;

export const RESULTADOS_COBRO = [
  { valor: 'no_contesta', texto: 'No contesta' },
  { valor: 'volver_a_llamar', texto: 'Volver a llamar' },
  { valor: 'pago_comprometido', texto: 'Pago comprometido' },
  { valor: 'informacion_enviada', texto: 'Información enviada' },
  { valor: 'se_niega', texto: 'Se niega a pagar' },
] as const;

export function claseDeEstadoCobro(estado: EstadoCobro): string {
  return { Pagada: 'st-vigente', 'Pago comprometido': 'st-vencer', 'En mora': 'st-vencida', Pendiente: 'st-off' }[estado];
}

export type EntradaBitacora = {
  clave: string;
  titulo: string;
  etiqueta: string | null;
  detalle: string;
  autor: string | null;
  fecha: string;
};

/** CA-1: gestiones y pagos en una sola línea de tiempo, de lo más reciente a lo más antiguo. */
export function entradasDeBitacora(b: Pick<BitacoraCobro, 'gestiones' | 'pagos'>): EntradaBitacora[] {
  const gestiones = b.gestiones.map((g) => ({
    clave: `g${g.id}`,
    titulo: `${g.canal_texto}`,
    etiqueta: g.resultado_texto,
    detalle: [
      g.observacion,
      g.fecha_compromiso ? `Compromiso: ${fechaIso(g.fecha_compromiso)}` : '',
      g.proximo_contacto ? `Próximo contacto: ${fechaIso(g.proximo_contacto)}` : '',
    ]
      .filter(Boolean)
      .join(' · '),
    autor: g.registrado_por,
    fecha: g.registrado_en,
  }));
  const pagos = b.pagos.map((p) => ({
    clave: `p${p.id}`,
    titulo: `Pago de ${pesos(p.valor)}`,
    etiqueta: null,
    detalle: [`Fecha del pago: ${fechaIso(p.fecha)}`, p.referencia ? `Ref. ${p.referencia}` : ''].filter(Boolean).join(' · '),
    autor: p.registrado_por,
    fecha: p.registrado_en,
  }));
  return [...gestiones, ...pagos].sort((a, b2) => b2.fecha.localeCompare(a.fecha));
}

export function obtenerBitacoraCobro(polizaId: number, signal?: AbortSignal): Promise<BitacoraCobro> {
  return pedir<BitacoraCobro>(`/polizas/${polizaId}/cobros`, { signal });
}

export function registrarGestion(polizaId: number, entrada: EntradaGestion): Promise<GestionCobro> {
  return pedir<GestionCobro>(`/polizas/${polizaId}/cobros`, { metodo: 'POST', cuerpo: entrada });
}

export function registrarPago(
  polizaId: number,
  entrada: { valor: string | null; fecha: string; referencia: string },
): Promise<PagoCobro> {
  return pedir<PagoCobro>(`/polizas/${polizaId}/pagos`, { metodo: 'POST', cuerpo: entrada });
}

// --- HU-030: siniestros e historial ---------------------------------------------------------

export type EstadoSiniestroRef = { id: number; nombre: string; color: string };

export type CambioSiniestro = {
  id: number;
  estado_anterior: string | null;
  estado_nuevo: string;
  usuario: string | null;
  fecha: string;
};

export type Siniestro = {
  id: number;
  numero: number;
  fecha_ocurrencia: string;
  descripcion: string;
  valor_reclamado: string;
  estado: EstadoSiniestroRef;
  fuera_de_vigencia: boolean;
  /** Traza de estados, del más reciente al más antiguo (RN-1). */
  cambios: CambioSiniestro[];
};

export type EntradaSiniestro = {
  fecha_ocurrencia: string;
  descripcion: string;
  valor_reclamado: string | null;
  confirmar_fuera_de_vigencia: boolean;
};

export function listarSiniestros(polizaId: number, signal?: AbortSignal): Promise<Siniestro[]> {
  return pedir<Siniestro[]>(`/polizas/${polizaId}/siniestros`, { signal });
}

export function registrarSiniestro(polizaId: number, entrada: EntradaSiniestro): Promise<Siniestro> {
  return pedir<Siniestro>(`/polizas/${polizaId}/siniestros`, { metodo: 'POST', cuerpo: entrada });
}

export function cambiarEstadoSiniestro(id: number, estadoId: number): Promise<Siniestro> {
  return pedir<Siniestro>(`/siniestros/${id}/estado`, { metodo: 'PATCH', cuerpo: { estado_id: estadoId } });
}

/** RN-3: los estados activos del catálogo de HU-006. */
export function estadosDeSiniestro(signal?: AbortSignal): Promise<EstadoSiniestro[]> {
  return pedir<EstadoSiniestro[]>('/parametros/estados-siniestro', { query: { activo: true }, signal });
}

export type EntradaHistorial = {
  id: number;
  tipo: string;
  etiqueta: string;
  resumen: string;
  usuario: string | null;
  fecha: string;
  poliza_id: number;
  poliza_numero: string;
  cambios: { campo: string; antes: unknown; despues: unknown }[];
};

export function historialDePoliza(polizaId: number, signal?: AbortSignal): Promise<EntradaHistorial[]> {
  return pedir<EntradaHistorial[]>(`/polizas/${polizaId}/historial`, { signal });
}

const CAMPOS_DINERO = new Set(['prima_neta', 'valor_iva', 'prima_total', 'total_pagar', 'valor_asegurado', 'saldo']);

export const ETIQUETA_CAMBIO: Record<string, string> = {
  prima_neta: 'Prima neta',
  valor_iva: 'IVA',
  prima_total: 'Prima anual',
  total_pagar: 'Total a pagar',
  valor_asegurado: 'Valor asegurado',
  saldo: 'Saldo',
  estado: 'Estado',
};

/** Un valor de "antes / después" del historial, con formato de dinero cuando corresponde. */
export function textoDeCambio(campo: string, valor: unknown): string {
  if (valor === null || valor === undefined || valor === '') return '—';
  if (CAMPOS_DINERO.has(campo)) return pesos(String(valor));
  return String(valor);
}
