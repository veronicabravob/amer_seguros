/** Emisión de pólizas desde el asistente (HU-014): tipos, llamadas y validación por paso. */

import { pedir } from './client';
import { campoDocumento, type DocumentoExigible } from './documentos';
import { errorDiaPago, formaDePeriodicidad, type FormaPago, type Periodicidad } from './expediente';
import type { PolizaDetalle } from './polizas';
import {
  cuerpoDeRiesgo,
  riesgosDeBorrador,
  validarRiesgos,
  type RiesgoFormulario,
} from './riesgos';

export type TipoPoliza = 'Individual' | 'Colectiva' | 'Agrupadora';

export const TIPOS_POLIZA: TipoPoliza[] = ['Individual', 'Colectiva', 'Agrupadora'];
// HU-050 CA-1: «Empresarial» (p. ej. la empresa que asegura los carros de sus empleados).
export const TIPOS_COLECTIVO = ['Empleados', 'Deudores', 'Estudiantes', 'Asociados', 'Empresarial'];
export const CRITERIOS_AGRUPACION = ['Por cliente', 'Por ramo', 'Por aseguradora'];

export const MENSAJE_OBLIGATORIO = 'Este campo es obligatorio';
export const MENSAJE_FIN = 'La fecha de fin debe ser posterior al inicio';
/** HU-051: la expedición se captura siempre (no se propone hoy ni el inicio). */
export const MENSAJE_EXPEDICION_OBLIGATORIA = 'La fecha de expedición es obligatoria';
export const MENSAJE_PRIMA = 'La prima debe ser mayor que cero';
export const MENSAJE_ASEGURADOS = 'Debe haber al menos un asegurado';

/** Lo que se captura en el asistente. Todo en texto, tal como lo escribe la persona. */
export type FormularioPoliza = {
  tipo: TipoPoliza;
  numero: string;
  cliente_id: number | null;
  cliente_nombre: string;
  aseguradora_id: number | null;
  ramo_id: number | null;
  tipo_colectivo: string;
  numero_asegurados: string;
  criterio_agrupacion: string;
  polizas_a_agrupar: string;
  fecha_inicio: string;
  fecha_fin: string;
  renovable: boolean;
  riesgo: string;
  /** Pesos, sólo dígitos. */
  prima_neta: string;
  valor_asegurado: string;
  /** Ajustes; vacío = la propuesta del ramo y la aseguradora (HU-014 RN-4). */
  gastos_expedicion: string;
  pct_iva: string;
  pct_comision: string;
  vendedor_id: number | null;
  fecha_expedicion: string;
  /** HU-033 D1: por omisión Única (contado); al renovar, la de la póliza de origen. */
  periodicidad: Periodicidad;
  /** HU-059: forma de pago; Contado = una cuota (periodicidad Única). */
  forma_pago: FormaPago;
  /** HU-059: '' = el número que da la vigencia; si no, de 1 a 12. */
  numero_cuotas: string;
  /** HU-059: '' = 30 días después del inicio del periodo; si no, de 1 a 31. */
  dia_pago: string;
  /** HU-044 D4: notas libres (opcional, hasta 2000 caracteres); la renovación no las hereda. */
  observaciones: string;
  /** HU-050: riesgos de la Colectiva (vehículos o personas); en otro tipo no viajan. */
  riesgos: RiesgoFormulario[];
};

/** HU-044 D4: largo máximo de las observaciones (el backend lo valida igual). */
export const MAX_OBSERVACIONES = 2000;

export function formularioVacio(): FormularioPoliza {
  return {
    tipo: 'Individual',
    numero: '',
    cliente_id: null,
    cliente_nombre: '',
    aseguradora_id: null,
    ramo_id: null,
    tipo_colectivo: '',
    numero_asegurados: '',
    criterio_agrupacion: '',
    polizas_a_agrupar: '',
    fecha_inicio: '',
    fecha_fin: '',
    renovable: true,
    riesgo: '',
    prima_neta: '',
    valor_asegurado: '',
    gastos_expedicion: '',
    pct_iva: '',
    pct_comision: '',
    vendedor_id: null,
    fecha_expedicion: '',
    periodicidad: 'Unica',
    forma_pago: 'Contado',
    numero_cuotas: '',
    dia_pago: '',
    observaciones: '',
    riesgos: [],
  };
}

/**
 * Errores por campo del formulario. HU-050: los de los riesgos usan la ruta del API
 * (`riesgos`, `riesgos[2].placa`).
 */
export type Errores = Partial<Record<keyof FormularioPoliza, string>> & { [ruta: `riesgos${string}`]: string | undefined };

/** HU-050: lo que el asistente sabe del ramo elegido (¿los riesgos llevan placa?). */
export type ContextoPaso = { conPlaca?: boolean };

/** HU-050 D9: en la Colectiva de vehículos, o con riesgos, los asegurados son los riesgos. */
export function aseguradosDerivados(f: FormularioPoliza, contexto: ContextoPaso = {}): boolean {
  return f.tipo === 'Colectiva' && (!!contexto.conPlaca || f.riesgos.length > 0);
}

/** HU-050 CA-4: con riesgos, la prima neta de la Colectiva es su suma. */
export function primaDeRiesgos(f: FormularioPoliza): boolean {
  return f.tipo === 'Colectiva' && f.riesgos.length > 0;
}

const vacio = (texto: string) => texto.trim() === '';

/** CA-2 / CA-3 / CA-4: lo que falta o no cuadra en un paso. El backend valida lo mismo. */
export function validarPaso(paso: number, f: FormularioPoliza, contexto: ContextoPaso = {}): Errores {
  const e: Errores = {};
  if (paso === 1) {
    if (vacio(f.numero)) e.numero = MENSAJE_OBLIGATORIO;
    if (f.cliente_id === null) e.cliente_id = MENSAJE_OBLIGATORIO;
    if (f.aseguradora_id === null) e.aseguradora_id = MENSAJE_OBLIGATORIO;
    if (f.ramo_id === null) e.ramo_id = MENSAJE_OBLIGATORIO;
    if (f.tipo === 'Colectiva') {
      if (vacio(f.tipo_colectivo)) e.tipo_colectivo = MENSAJE_OBLIGATORIO;
      // HU-050: con riesgos (o en vehículos) el número de asegurados sale de ellos.
      if (aseguradosDerivados(f, contexto)) {
        // Nada que escribir.
      } else if (vacio(f.numero_asegurados)) e.numero_asegurados = MENSAJE_OBLIGATORIO;
      else if (Number(f.numero_asegurados) < 1) e.numero_asegurados = MENSAJE_ASEGURADOS;
    }
    if (f.tipo === 'Agrupadora' && vacio(f.criterio_agrupacion)) e.criterio_agrupacion = MENSAJE_OBLIGATORIO;
  }
  if (paso === 2) {
    if (vacio(f.fecha_inicio)) e.fecha_inicio = MENSAJE_OBLIGATORIO;
    if (vacio(f.fecha_fin)) e.fecha_fin = MENSAJE_OBLIGATORIO;
    // Fechas ISO (aaaa-mm-dd): se comparan como texto.
    if (!e.fecha_inicio && !e.fecha_fin && f.fecha_fin <= f.fecha_inicio) e.fecha_fin = MENSAJE_FIN;
    if (f.tipo === 'Individual' && vacio(f.riesgo)) e.riesgo = MENSAJE_OBLIGATORIO;
    if (f.tipo === 'Colectiva') {
      const fechas = !e.fecha_inicio && !e.fecha_fin ? { inicio: f.fecha_inicio, fin: f.fecha_fin } : {};
      Object.assign(e, validarRiesgos(f.riesgos, { conPlaca: !!contexto.conPlaca, ...fechas }));
    }
  }
  if (paso === 3) {
    if (vacio(f.prima_neta)) e.prima_neta = MENSAJE_OBLIGATORIO;
    else if (Number(f.prima_neta) <= 0) e.prima_neta = MENSAJE_PRIMA;
    if (f.forma_pago !== 'Contado') {
      const dia = errorDiaPago(f.dia_pago);
      if (dia) e.dia_pago = dia;
    }
  }
  if (paso === 4) {
    if (f.vendedor_id === null) e.vendedor_id = MENSAJE_OBLIGATORIO;
    // HU-051: obligatoria; desde el ajuste del 06-dic puede ser posterior al inicio.
    if (vacio(f.fecha_expedicion)) e.fecha_expedicion = MENSAJE_EXPEDICION_OBLIGATORIA;
  }
  return e;
}

/** Paso donde vive cada campo: un error del API lleva a ese paso (design D6). */
export const PASO_DE_CAMPO: Record<string, number> = {
  tipo: 1,
  numero: 1,
  cliente_id: 1,
  aseguradora_id: 1,
  ramo_id: 1,
  tipo_colectivo: 1,
  numero_asegurados: 1,
  criterio_agrupacion: 1,
  polizas_a_agrupar: 1,
  fecha_inicio: 2,
  fecha_fin: 2,
  renovable: 2,
  riesgo: 2,
  observaciones: 2,
  prima_neta: 3,
  valor_asegurado: 3,
  gastos_expedicion: 3,
  pct_iva: 3,
  pct_comision: 3,
  pct_retencion: 3,
  periodicidad: 3,
  forma_pago: 3,
  numero_cuotas: 3,
  dia_pago: 3,
  vendedor_id: 4,
  fecha_expedicion: 4,
};

/** Paso de un campo del API; los de los riesgos (`riesgos[2].placa`) viven en el paso 2. */
export function pasoDeCampo(campo: string): number | undefined {
  if (campo === 'riesgos' || campo.startsWith('riesgos[')) return 2;
  return PASO_DE_CAMPO[campo];
}

/** "1.234.567" o "$ 1.234.567" → "1234567". */
export const soloDigitos = (texto: string) => texto.replace(/\D/g, '');

/** "19,5" → "19.5"; vacío → null (toma la propuesta). */
export function porcentajeDe(texto: string): string | null {
  const limpio = texto.trim().replace(',', '.');
  return limpio === '' ? null : limpio;
}

const opcional = (texto: string) => (vacio(texto) ? null : texto.trim());
const entero = (texto: string) => (vacio(texto) ? null : Number(texto));

/** HU-059: forma, número de cuotas y día; con Contado no viajan ni el número ni el día. */
export function cuerpoDePlan(f: Pick<FormularioPoliza, 'forma_pago' | 'numero_cuotas' | 'dia_pago'>) {
  const aPlazos = f.forma_pago !== 'Contado';
  return {
    forma_pago: f.forma_pago,
    numero_cuotas: aPlazos ? entero(f.numero_cuotas) : null,
    dia_pago: aPlazos ? entero(f.dia_pago) : null,
  };
}

/** El cuerpo de `POST /api/polizas`. */
export function cuerpoDeEmision(f: FormularioPoliza): Record<string, unknown> {
  return {
    tipo: f.tipo,
    numero: f.numero.trim(),
    cliente_id: f.cliente_id,
    aseguradora_id: f.aseguradora_id,
    ramo_id: f.ramo_id,
    tipo_colectivo: f.tipo === 'Colectiva' ? opcional(f.tipo_colectivo) : null,
    numero_asegurados: f.tipo === 'Colectiva' ? entero(f.numero_asegurados) : null,
    criterio_agrupacion: f.tipo === 'Agrupadora' ? opcional(f.criterio_agrupacion) : null,
    polizas_a_agrupar: f.tipo === 'Agrupadora' ? entero(f.polizas_a_agrupar) : null,
    fecha_inicio: f.fecha_inicio,
    fecha_fin: f.fecha_fin,
    renovable: f.renovable,
    riesgo: f.riesgo.trim(),
    prima_neta: f.prima_neta,
    valor_asegurado: opcional(f.valor_asegurado),
    gastos_expedicion: opcional(f.gastos_expedicion),
    pct_iva: porcentajeDe(f.pct_iva),
    pct_comision: porcentajeDe(f.pct_comision),
    vendedor_id: f.vendedor_id,
    fecha_expedicion: opcional(f.fecha_expedicion),
    periodicidad: f.periodicidad,
    ...cuerpoDePlan(f),
    observaciones: f.observaciones.trim(),
    // HU-050: la placa sólo si el ramo es de vehículos; el backend lo vuelve a decidir.
    riesgos: f.tipo === 'Colectiva' ? f.riesgos.map((r) => cuerpoDeRiesgo(r, true)) : [],
  };
}

/** HU-032: los archivos de los documentos obligatorios elegidos en el paso 4. */
export type ArchivosDocumentos = Partial<Record<DocumentoExigible, File | null>>;

/**
 * HU-052: un documento adicional (tipo «Otro») con el nombre que lo identifica («Cámara de
 * comercio», «Pagaré»…). `clave` sólo identifica la fila en la pantalla.
 */
export type OtroDocumento = { clave: number; archivo: File; nombre: string };

/** HU-052: el backend admite hasta 120 caracteres por nombre y 20 documentos adicionales. */
export const MAX_NOMBRE_DOCUMENTO = 120;
export const MAX_OTROS_DOCUMENTOS = 20;
export const MENSAJE_NOMBRE_DOCUMENTO = 'Escribe el nombre del documento (p. ej. «Cámara de comercio»)';

/** Campo de los errores del API para el documento adicional `indice`: `otro_documento_<i>`. */
export const campoOtroDocumento = (indice: number) => `otro_documento_${indice}`;

/**
 * HU-032 D3: el multipart de la emisión con documentos: `datos` lleva el mismo JSON de
 * `POST /api/polizas` y cada archivo va en `documento_<tipo>`.
 */
export function formularioConDocumentos(
  f: FormularioPoliza,
  archivos: ArchivosDocumentos,
  otros: readonly OtroDocumento[] = [],
): FormData {
  const formulario = new FormData();
  formulario.append('datos', JSON.stringify(cuerpoDeEmision(f)));
  for (const [tipo, archivo] of Object.entries(archivos) as [DocumentoExigible, File | null][]) {
    if (archivo) formulario.append(campoDocumento(tipo), archivo);
  }
  // HU-052: cada adicional en `otros_documentos` y sus nombres, en el mismo orden, en JSON.
  if (otros.length > 0) {
    for (const otro of otros) formulario.append('otros_documentos', otro.archivo);
    formulario.append('otros_nombres', JSON.stringify(otros.map((o) => o.nombre.trim())));
  }
  return formulario;
}

/** `POST /api/polizas/con-documentos`: la emisión siempre viaja con sus documentos (D3). */
export function emitirPoliza(
  f: FormularioPoliza,
  archivos: ArchivosDocumentos = {},
  otros: readonly OtroDocumento[] = [],
): Promise<PolizaDetalle> {
  return pedir<PolizaDetalle>('/polizas/con-documentos', {
    metodo: 'POST',
    cuerpo: formularioConDocumentos(f, archivos, otros),
  });
}

/** HU-044 D2: la póliza que ya usa el número (en cualquier aseguradora). */
export type PolizaExistente = { id: number; numero: string; aseguradora: string; cliente: string };
export type NumeroDisponible = {
  disponible: boolean;
  mensaje: string;
  poliza?: PolizaExistente | null;
  /** La existente es de la misma aseguradora: bloquea. */
  misma_aseguradora?: boolean;
};

/**
 * `GET /api/polizas/validar-numero?num=&aseguradora=` (HU-044 D2): el mismo número en la misma
 * aseguradora no está disponible; en otra (o sin aseguradora) sólo se avisa con la existente.
 */
export function validarNumero(
  numero: string,
  aseguradora: number | null = null,
  signal?: AbortSignal,
): Promise<NumeroDisponible> {
  return pedir('/polizas/validar-numero', { query: { num: numero, aseguradora: aseguradora ?? undefined }, signal });
}

/** Vendedor del paso 4 (HU-017 D1): el Administrador ve todos los activos; el Asesor, el suyo. */
export type VendedorAsignable = { id: number; nombre: string; sede: string | null };

export function listarVendedoresAsignables(signal?: AbortSignal): Promise<VendedorAsignable[]> {
  return pedir<VendedorAsignable[]>('/polizas/vendedores', { signal });
}

// --- borrador (CA-8) -------------------------------------------------------------------------

export type Borrador = { datos: Partial<FormularioPoliza>; paso: number; actualizado_en: string };

export function obtenerBorrador(signal?: AbortSignal): Promise<Borrador> {
  return pedir<Borrador>('/polizas/borrador', { signal });
}

export function guardarBorrador(datos: FormularioPoliza, paso: number): Promise<Borrador> {
  return pedir<Borrador>('/polizas/borrador', { metodo: 'POST', cuerpo: { datos, paso } });
}

export function descartarBorrador(): Promise<void> {
  return pedir<void>('/polizas/borrador', { metodo: 'DELETE' });
}

/** Un borrador guardado sobre el formulario vacío (ignora claves que ya no existen). */
export function formularioDeBorrador(datos: Partial<FormularioPoliza>): FormularioPoliza {
  const base = formularioVacio();
  const resultado = { ...base } as Record<string, unknown>;
  for (const clave of Object.keys(base)) {
    if (clave === 'riesgos') {
      // HU-050 CA-5: los riesgos del borrador, sólo con sus textos.
      resultado.riesgos = riesgosDeBorrador((datos as Record<string, unknown>).riesgos);
      continue;
    }
    const valor = (datos as Record<string, unknown>)[clave];
    if (valor !== undefined && (valor === null || typeof valor === typeof (base as Record<string, unknown>)[clave] || (base as Record<string, unknown>)[clave] === null)) {
      resultado[clave] = valor;
    }
  }
  // HU-059: un borrador anterior no trae la forma; sale de su periodicidad.
  if ((datos as Record<string, unknown>).forma_pago === undefined) {
    resultado.forma_pago = formaDePeriodicidad(resultado.periodicidad as Periodicidad);
  }
  return resultado as FormularioPoliza;
}

/** Hoy en la hora local, en ISO (aaaa-mm-dd). */
export function hoyIso(ahora: Date = new Date()): string {
  const mes = String(ahora.getMonth() + 1).padStart(2, '0');
  const dia = String(ahora.getDate()).padStart(2, '0');
  return `${ahora.getFullYear()}-${mes}-${dia}`;
}

// --- renovación (HU-016) ---------------------------------------------------------------------

/** `GET /api/polizas/{id}/renovacion`: disponibilidad y datos heredados (CA-1, CA-4). */
export type PropuestaRenovacion = {
  poliza_id: number;
  numero: string;
  disponible: boolean;
  motivo: string;
  datos: {
    tipo: TipoPoliza;
    cliente_id: number;
    cliente_nombre: string;
    aseguradora_id: number;
    ramo_id: number;
    riesgo: string;
    tipo_colectivo: string;
    numero_asegurados: number | null;
    criterio_agrupacion: string;
    polizas_a_agrupar: number | null;
    fecha_inicio: string;
    fecha_fin: string;
    renovable: boolean;
    prima_neta: string;
    valor_asegurado: string;
    vendedor_id: number | null;
    periodicidad: Periodicidad;
    /** HU-059: el plan de pago de la póliza de origen (si el API lo envía). */
    forma_pago?: FormaPago;
    numero_cuotas?: number | null;
    dia_pago?: number | null;
    /** HU-050 D8: los riesgos activos, con la fecha de ingreso de la renovación. */
    riesgos?: {
      fecha_ingreso: string;
      placa: string;
      nombre_asegurado: string;
      numero_identificacion: string;
      prima_neta: string;
    }[];
  };
};

export function obtenerRenovacion(id: number, signal?: AbortSignal): Promise<PropuestaRenovacion> {
  return pedir<PropuestaRenovacion>(`/polizas/${id}/renovacion`, { signal });
}

/** Pesos decimales del API ("1000000.00") como dígitos del campo ("1000000"). */
const pesosEnteros = (valor: string) => (Number(valor) > 0 ? String(Math.round(Number(valor))) : '');

/** El asistente precargado con la propuesta; el número se captura de nuevo (D1). */
export function formularioDeRenovacion(p: PropuestaRenovacion): FormularioPoliza {
  const d = p.datos;
  return {
    ...formularioVacio(),
    tipo: d.tipo,
    cliente_id: d.cliente_id,
    cliente_nombre: d.cliente_nombre,
    aseguradora_id: d.aseguradora_id,
    ramo_id: d.ramo_id,
    riesgo: d.riesgo,
    tipo_colectivo: d.tipo_colectivo ?? '',
    numero_asegurados: d.numero_asegurados === null ? '' : String(d.numero_asegurados),
    criterio_agrupacion: d.criterio_agrupacion ?? '',
    polizas_a_agrupar: d.polizas_a_agrupar === null ? '' : String(d.polizas_a_agrupar),
    fecha_inicio: d.fecha_inicio,
    fecha_fin: d.fecha_fin,
    renovable: d.renovable,
    prima_neta: pesosEnteros(d.prima_neta),
    valor_asegurado: pesosEnteros(d.valor_asegurado),
    vendedor_id: d.vendedor_id,
    periodicidad: d.periodicidad,
    forma_pago: d.forma_pago ?? formaDePeriodicidad(d.periodicidad),
    numero_cuotas: d.numero_cuotas == null ? '' : String(d.numero_cuotas),
    dia_pago: d.dia_pago == null ? '' : String(d.dia_pago),
    riesgos: (d.riesgos ?? []).map((r) => ({
      fecha_ingreso: r.fecha_ingreso,
      placa: r.placa,
      nombre_asegurado: r.nombre_asegurado,
      numero_identificacion: r.numero_identificacion,
      prima_neta: pesosEnteros(r.prima_neta),
    })),
  };
}

/** `POST /api/polizas/{id}/renovar/con-documentos`: el mismo cuerpo de la emisión (D6, HU-032). */
export function renovarPoliza(
  id: number,
  f: FormularioPoliza,
  archivos: ArchivosDocumentos = {},
  otros: readonly OtroDocumento[] = [],
): Promise<PolizaDetalle> {
  return pedir<PolizaDetalle>(`/polizas/${id}/renovar/con-documentos`, {
    metodo: 'POST',
    cuerpo: formularioConDocumentos(f, archivos, otros),
  });
}
