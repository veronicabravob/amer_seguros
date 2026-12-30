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

/** HU-054: cobro adicional o devolución (exclusión o retiro). */
export type TipoMovimiento = 'cobro' | 'devolucion';

export type Anexo = {
  id: number;
  numero: number;
  motivo_id: number;
  motivo: string;
  /** La fecha de inicio (nombre anterior a HU-054). */
  fecha: string;
  fecha_inicio: string;
  fecha_expedicion: string | null;
  descripcion: string;
  /** `null` si el anexo no mueve la prima. */
  tipo_movimiento: TipoMovimiento | null;
  /** Prima neta del anexo, con signo (`null` sin prima). */
  prima_neta: string | null;
  valor_iva: string;
  prima_total: string;
  total_pagar: string;
  valor_asegurado: string | null;
  cambia_valores: boolean;
  anterior: ValoresAnexo | null;
  nueva: ValoresAnexo | null;
  creado_por: string | null;
  creado_en: string;
};

export type EntradaAnexo = {
  motivo_id: number | null;
  fecha_expedicion: string;
  fecha_inicio: string;
  descripcion: string;
  tipo_movimiento: TipoMovimiento;
  /** Prima neta del anexo, sin signo; `null` = sin movimiento de prima. */
  prima_neta: string | null;
  /** `null` = sin cambio. */
  valor_asegurado: string | null;
};

/** HU-054: «+$ 380.000» o «−$ 100.000». */
export function pesosConSigno(valor: string | number): string {
  const n = Number(valor);
  return `${n < 0 ? '−' : '+'}${pesos(Math.abs(n))}`;
}

/**
 * HU-054: vista previa del IVA y el total de la prima del anexo con el % de la póliza (el backend
 * liquida; aquí sólo se muestra). Redondeo al peso, 0,5 hacia arriba, como `al_peso`.
 */
export function previsualizarAnexo(prima: string | null, pctIva: string | number): { iva: number; total: number } | null {
  const neta = Number(prima);
  if (prima === null || !Number.isFinite(neta) || neta <= 0) return null;
  const iva = Math.round((neta * Number(pctIva)) / 100);
  return { iva, total: neta + iva };
}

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
  /** HU-052: nombre del documento («Cámara de comercio»); `null` si no se le dio. */
  descripcion: string | null;
  subido_por: string | null;
  subido_en: string;
};

/** RN-1: 70 MB. El backend vuelve a validar (formato por contenido incluido). */
export const TAMANO_MAXIMO_ARCHIVO = 70 * 1024 * 1024;
export const FORMATOS_ARCHIVO = {
  extensiones: ['.pdf', '.jpg', '.jpeg', '.png', '.docx', '.xlsx'],
  accept:
    '.pdf,.jpg,.jpeg,.png,.docx,.xlsx,application/pdf,image/jpeg,image/png,' +
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document,' +
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  texto: 'PDF, JPG, PNG, DOCX o XLSX',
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

/** Multipart con `archivo` y, si se eligieron, `tipo_documento` (HU-032) y `descripcion` (HU-052). */
export function subirArchivo(
  polizaId: number,
  archivo: File,
  tipoDocumento = '',
  descripcion = '',
): Promise<ArchivoPoliza> {
  const formulario = new FormData();
  formulario.append('archivo', archivo);
  if (tipoDocumento !== '') formulario.append('tipo_documento', tipoDocumento);
  if (descripcion.trim() !== '') formulario.append('descripcion', descripcion.trim());
  return pedir<ArchivoPoliza>(`/polizas/${polizaId}/archivos`, { metodo: 'POST', cuerpo: formulario });
}

/** HU-052: cambia el nombre del documento (vacío lo quita, salvo en el tipo «Otro»). */
export function renombrarArchivo(id: number, descripcion: string): Promise<ArchivoPoliza> {
  return pedir<ArchivoPoliza>(`/archivos/${id}`, { metodo: 'PATCH', cuerpo: { descripcion: descripcion.trim() } });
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

/** HU-033: quién recibió el pago (`sin_dato` sólo en los pagos anteriores a HU-033). */
export type RecibidoPor = 'amer' | 'aseguradora' | 'sin_dato';

export type AplicacionPago = { cuota_id: number; numero: number; valor: string };

export type PagoCobro = {
  id: number;
  valor: string;
  fecha: string;
  referencia: string;
  recibido_por: RecibidoPor;
  recibido_por_texto: string;
  medio: string;
  medio_texto: string;
  aplicaciones: AplicacionPago[];
  /** HU-034: recibo de caja (sólo si lo recibió AMER; en un reverso, el del pago revertido). */
  recibo_id?: number | null;
  recibo_numero?: string | null;
  /** HU-034 D5: si es un reverso (valor negativo), el pago que revierte. */
  reversa_de_id?: number | null;
  /** HU-034: el pago tiene reverso (su recibo se anuló). */
  anulado?: boolean;
  registrado_por: string | null;
  registrado_en: string;
};

/** HU-033 D4: estado derivado de la cuota. */
export type EstadoCuota = 'Pagada' | 'Vencida' | 'Parcial' | 'Pendiente';

export type CuotaCartera = {
  id: number;
  numero: number;
  total_cuotas: number;
  /** "3/12". */
  etiqueta: string;
  fecha_vencimiento: string;
  valor: string;
  pagado: string;
  saldo: string;
  estado: EstadoCuota;
  dias_mora: number;
  /** HU-060 CA-4b: n.º de recibo de la aseguradora de esa cuota (cambia cada mes). */
  numero_recibo_aseguradora?: string;
};

export type Periodicidad = 'Unica' | 'Anual' | 'Semestral' | 'Trimestral' | 'Bimestral' | 'Mensual';

/** HU-033 D1, en el orden en que se ofrecen. */
export const PERIODICIDADES: readonly { valor: Periodicidad; texto: string }[] = [
  { valor: 'Unica', texto: 'Única (contado)' },
  { valor: 'Anual', texto: 'Anual' },
  { valor: 'Semestral', texto: 'Semestral' },
  { valor: 'Trimestral', texto: 'Trimestral' },
  { valor: 'Bimestral', texto: 'Bimestral' },
  { valor: 'Mensual', texto: 'Mensual' },
];

/** HU-059: forma de pago. «Fraccionado» sólo se ofrece si la póliza ya lo tiene. */
export type FormaPago = 'Contado' | 'Financiado' | 'Acuerdo' | 'Fraccionado';

export const FORMAS_PAGO: readonly { valor: FormaPago; texto: string }[] = [
  { valor: 'Contado', texto: 'Contado' },
  { valor: 'Financiado', texto: 'Financiado' },
  { valor: 'Acuerdo', texto: 'Acuerdo de pago' },
];

/** Las formas que se ofrecen: las tres de HU-059 y, si la póliza ya la tiene, Fraccionado. */
export function formasPagoPara(actual: string | null | undefined): readonly { valor: FormaPago; texto: string }[] {
  return actual === 'Fraccionado' ? [...FORMAS_PAGO, { valor: 'Fraccionado', texto: 'Fraccionado' }] : FORMAS_PAGO;
}

/** HU-059 RN-3: de 1 a 12 cuotas. */
export const MAX_CUOTAS = 12;
export const NUMEROS_DE_CUOTAS: readonly number[] = Array.from({ length: MAX_CUOTAS }, (_, i) => i + 1);
export const MENSAJE_DIA_PAGO = 'El día de pago va de 1 a 31';

/** HU-059 CA-1: vacío es válido (regla de 30 días); si no, de 1 a 31. */
export function errorDiaPago(texto: string): string | undefined {
  if (texto.trim() === '') return undefined;
  const dia = Number(texto);
  return Number.isInteger(dia) && dia >= 1 && dia <= 31 ? undefined : MENSAJE_DIA_PAGO;
}

/** HU-059: Contado paga de una (Única); a plazos no puede ser Única (pasa a Mensual). */
export function periodicidadParaForma(forma: FormaPago | '', periodicidad: Periodicidad | ''): Periodicidad | '' {
  if (forma === 'Contado') return 'Unica';
  if (forma !== '' && (periodicidad === 'Unica' || periodicidad === '')) return 'Mensual';
  return periodicidad;
}

/** La forma que corresponde a una periodicidad cuando no se sabe (borradores y renovaciones). */
export function formaDePeriodicidad(periodicidad: Periodicidad | '' | null | undefined): FormaPago {
  return !periodicidad || periodicidad === 'Unica' ? 'Contado' : 'Financiado';
}

/** HU-059: los campos del plan de pago tal como se escriben ('' = sin definir / automático). */
export type ValoresPlan = {
  forma_pago: FormaPago | '';
  periodicidad: Periodicidad | '';
  /** '' = el que da la vigencia. */
  numero_cuotas: string;
  /** '' = la regla de 30 días. */
  dia_pago: string;
};

export type CampoPlan = keyof ValoresPlan;

/** Al cambiar la forma o la periodicidad, las dos quedan coherentes (Contado = Única). */
export function cambiosDePlan(actual: ValoresPlan, campo: CampoPlan, valor: string): Partial<ValoresPlan> {
  if (campo === 'forma_pago') {
    const forma = valor as FormaPago;
    const periodicidad = periodicidadParaForma(forma, actual.periodicidad);
    return forma === 'Contado'
      ? { forma_pago: forma, periodicidad, numero_cuotas: '', dia_pago: '' }
      : { forma_pago: forma, periodicidad };
  }
  if (campo === 'periodicidad') {
    const periodicidad = valor as Periodicidad;
    if (periodicidad === 'Unica') return { periodicidad, forma_pago: 'Contado', numero_cuotas: '', dia_pago: '' };
    if (actual.forma_pago === 'Contado') return { periodicidad, forma_pago: 'Financiado' };
    return { periodicidad };
  }
  if (campo === 'dia_pago') return { dia_pago: valor.replace(/\D/g, '').slice(0, 2) };
  return { [campo]: valor };
}

/** Acuerdo de pago: «Faltan $ X» / «Sobran $ X» o `null` si las cuotas suman el total. */
export function diferenciaDeAcuerdo(valores: readonly string[], total: string | number): string | null {
  const suma = valores.reduce((t, v) => t + (Number(v) || 0), 0);
  const diferencia = Math.round(Number(total)) - Math.round(suma);
  if (diferencia === 0) return null;
  return diferencia > 0 ? `Faltan ${pesos(diferencia)}` : `Sobran ${pesos(-diferencia)}`;
}

/** HU-033 D6: quién recibió un pago nuevo. */
export const RECIBIDO_POR: readonly { valor: Exclude<RecibidoPor, 'sin_dato'>; texto: string }[] = [
  { valor: 'amer', texto: 'AMER' },
  { valor: 'aseguradora', texto: 'Aseguradora directo' },
];

export const MEDIOS_PAGO = [
  { valor: 'efectivo', texto: 'Efectivo' },
  { valor: 'transferencia', texto: 'Transferencia' },
  { valor: 'consignacion', texto: 'Consignación' },
  { valor: 'tarjeta', texto: 'Tarjeta' },
  { valor: 'link_aseguradora', texto: 'Link de pago de la aseguradora' },
  { valor: 'otro', texto: 'Otro' },
] as const;

/** "Vencida · 10 días" para las vencidas; el estado tal cual para las demás. */
export function textoDeEstadoCuota(c: Pick<CuotaCartera, 'estado' | 'dias_mora'>): string {
  if (c.estado !== 'Vencida') return c.estado;
  return `Vencida · ${c.dias_mora} ${c.dias_mora === 1 ? 'día' : 'días'}`;
}

export function claseDeEstadoCuota(estado: EstadoCuota): string {
  return { Pagada: 'st-vigente', Vencida: 'st-vencida', Parcial: 'st-vencer', Pendiente: 'st-off' }[estado];
}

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
  /** HU-033: cartera. */
  periodicidad: string | null;
  periodicidad_valor: Periodicidad | null;
  puede_cambiar_periodicidad: boolean;
  /** HU-059: plan de pago. */
  forma_pago: FormaPago;
  dia_pago: number | null;
  numero_cuotas: number | null;
  /** Acuerdo de pago con valores propios por cuota; vacío = cuotas iguales. */
  valores_cuotas: string[];
  puede_cambiar_plan: boolean;
  /** «Financiado · Mensual · 10 cuotas · día 16». */
  plan_texto: string;
  cuotas_vencidas: number;
  saldo_vencido: string;
  cuotas: CuotaCartera[];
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
  /** HU-034: enlace al recibo de caja del pago (o del pago revertido). */
  recibo?: { id: number; numero: string } | null;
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
  const pagos = b.pagos.map((p) => {
    const reverso = p.reversa_de_id != null;
    const recibo = p.recibo_numero ? { id: p.recibo_id ?? 0, numero: p.recibo_numero } : null;
    return {
      clave: `p${p.id}`,
      // HU-034 D5: el reverso de un recibo anulado lleva el valor en negativo.
      titulo: reverso ? `Anulación de pago −${pesos(Math.abs(Number(p.valor)))}` : `Pago de ${pesos(p.valor)}`,
      etiqueta: p.anulado ? 'Anulado' : null,
      detalle: [
        reverso ? `Fecha de la anulación: ${fechaIso(p.fecha)}` : `Fecha del pago: ${fechaIso(p.fecha)}`,
        reverso ? '' : recibidoDe(p),
        p.referencia ? `Ref. ${p.referencia}` : '',
        cuotasDe(p),
      ]
        .filter(Boolean)
        .join(' · '),
      autor: p.registrado_por,
      fecha: p.registrado_en,
      recibo,
    };
  });
  return [...gestiones, ...pagos].sort((a, b2) => b2.fecha.localeCompare(a.fecha));
}

/** HU-033: "Recibió AMER · Transferencia" (sin medio en los pagos anteriores). */
export function recibidoDe(p: Pick<PagoCobro, 'recibido_por_texto' | 'medio_texto'>): string {
  return [`Recibió ${p.recibido_por_texto}`, p.medio_texto].filter(Boolean).join(' · ');
}

/** HU-033: "Cuotas 1 y 2" / "Cuota 3" a las que se aplicó el pago. */
export function cuotasDe(p: Pick<PagoCobro, 'aplicaciones'>): string {
  const numeros = [...p.aplicaciones].sort((a, b) => a.numero - b.numero).map((a) => String(a.numero));
  if (numeros.length === 0) return '';
  if (numeros.length === 1) return `Cuota ${numeros[0]}`;
  return `Cuotas ${numeros.slice(0, -1).join(', ')} y ${numeros[numeros.length - 1]}`;
}

export function obtenerBitacoraCobro(polizaId: number, signal?: AbortSignal): Promise<BitacoraCobro> {
  return pedir<BitacoraCobro>(`/polizas/${polizaId}/cobros`, { signal });
}

export function registrarGestion(polizaId: number, entrada: EntradaGestion): Promise<GestionCobro> {
  return pedir<GestionCobro>(`/polizas/${polizaId}/cobros`, { metodo: 'POST', cuerpo: entrada });
}

export type EntradaPago = {
  valor: string | null;
  fecha: string;
  referencia: string;
  recibido_por: Exclude<RecibidoPor, 'sin_dato'>;
  medio: string;
  /** Cuota a la que se abona primero; `null` = las más antiguas. */
  cuota_id: number | null;
};

export function registrarPago(polizaId: number, entrada: EntradaPago): Promise<PagoCobro> {
  return pedir<PagoCobro>(`/polizas/${polizaId}/pagos`, { metodo: 'POST', cuerpo: entrada });
}

/** HU-033: `PUT /api/polizas/{id}/periodicidad`; devuelve la cartera actualizada. */
export function cambiarPeriodicidad(polizaId: number, periodicidad: Periodicidad): Promise<BitacoraCobro> {
  return pedir<BitacoraCobro>(`/polizas/${polizaId}/periodicidad`, { metodo: 'PUT', cuerpo: { periodicidad } });
}

/** HU-059: el cuerpo de la vista previa y del guardado del plan de pago. */
export type PlanPagoIn = {
  forma_pago: FormaPago;
  periodicidad: Periodicidad;
  numero_cuotas: number | null;
  dia_pago: number | null;
  valores_cuotas: string[] | null;
};

export type CuotaPrevista = {
  numero: number;
  fecha_vencimiento: string;
  valor: string;
  pagado: string;
  /** Ya tiene abonos: se conserva tal cual. */
  conservada: boolean;
};

export type VistaPreviaPlan = {
  cuotas: CuotaPrevista[];
  pagado: string;
  pendiente: string;
  /** «Ya hay $ X pagados; el plan nuevo reparte los $ Y pendientes». */
  aviso: string | null;
  advertencias: string[];
};

/** HU-059: `POST /api/polizas/{id}/plan-de-pago/vista-previa` (no guarda). */
export function vistaPreviaPlan(polizaId: number, plan: PlanPagoIn): Promise<VistaPreviaPlan> {
  return pedir<VistaPreviaPlan>(`/polizas/${polizaId}/plan-de-pago/vista-previa`, { metodo: 'POST', cuerpo: plan });
}

/** HU-059: `PUT /api/polizas/{id}/plan-de-pago`; devuelve la cartera actualizada. */
export function guardarPlanPago(polizaId: number, plan: PlanPagoIn): Promise<BitacoraCobro> {
  return pedir<BitacoraCobro>(`/polizas/${polizaId}/plan-de-pago`, { metodo: 'PUT', cuerpo: plan });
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

/** HU-053: un cambio del número de radicado o de la observación, con quién y cuándo. */
export type EdicionSiniestro = {
  id: number;
  campo: 'numero_radicado' | 'observacion';
  campo_texto: string;
  antes: string;
  despues: string;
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
  /** HU-053: radicado ante la aseguradora ('' si aún no se radica) y nota de la gestión. */
  numero_radicado: string;
  observacion: string;
  /** Traza de estados, del más reciente al más antiguo (RN-1). */
  cambios: CambioSiniestro[];
  /** HU-053: cambios de radicado y observación, del más reciente al más antiguo. */
  ediciones: EdicionSiniestro[];
};

export type EntradaSiniestro = {
  fecha_ocurrencia: string;
  descripcion: string;
  valor_reclamado: string | null;
  confirmar_fuera_de_vigencia: boolean;
  /** HU-053: opcionales al registrar. */
  numero_radicado?: string;
  observacion?: string;
};

/** HU-053: límites del backend. */
export const MAX_RADICADO = 40;
export const MAX_OBSERVACION_SINIESTRO = 2000;

/** HU-053: `PATCH /api/siniestros/{id}`; sólo cambia lo que se envía. */
export function actualizarGestionSiniestro(
  id: number,
  gestion: { numero_radicado?: string; observacion?: string },
): Promise<Siniestro> {
  return pedir<Siniestro>(`/siniestros/${id}`, { metodo: 'PATCH', cuerpo: gestion });
}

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

const CAMPOS_DINERO = new Set([
  'prima_neta',
  'valor_iva',
  'prima_total',
  'total_pagar',
  'valor_asegurado',
  'saldo',
  'devolucion',
  // HU-056.
  'gastos_expedicion',
]);

export const ETIQUETA_CAMBIO: Record<string, string> = {
  prima_neta: 'Prima neta',
  valor_iva: 'IVA',
  prima_total: 'Prima anual',
  total_pagar: 'Total a pagar',
  valor_asegurado: 'Valor asegurado',
  saldo: 'Saldo',
  estado: 'Estado',
  // HU-044 D4.
  observaciones: 'Observaciones',
  // HU-045 D7.
  devolucion: 'Devolución de prima',
  // HU-056 D8: la edición de la póliza.
  numero: 'Número',
  cliente: 'Tomador',
  asegurado: 'Asegurado',
  relacion_asegurado: 'Relación tomador / asegurado',
  aseguradora: 'Aseguradora',
  ramo: 'Ramo',
  tipo_colectivo: 'Tipo de colectivo',
  numero_asegurados: 'Número de asegurados',
  criterio_agrupacion: 'Criterio de agrupación',
  polizas_a_agrupar: 'Pólizas a agrupar',
  riesgo: 'Riesgo',
  renovable: 'Renovable',
  beneficiario_oneroso_nombre: 'Beneficiario oneroso',
  beneficiario_oneroso_documento: 'Documento del beneficiario',
  beneficiario_en_remision: 'Beneficiario en la remisión',
  vendedor: 'Vendedor',
  sede: 'Sede',
  asesor: 'Cuenta dueña',
  fecha_expedicion: 'Fecha de expedición',
  fecha_inicio: 'Inicio de vigencia',
  fecha_fin: 'Fin de vigencia',
  periodicidad: 'Periodicidad',
  forma_pago: 'Forma de pago',
  numero_cuotas: 'Número de cuotas',
  dia_pago: 'Día de pago',
  valores_cuotas: 'Valores de las cuotas',
  gastos_expedicion: 'Gastos de expedición',
  pct_iva: '% IVA',
};

/** Un valor de "antes / después" del historial, con formato de dinero cuando corresponde. */
export function textoDeCambio(campo: string, valor: unknown): string {
  if (valor === null || valor === undefined || valor === '') return '—';
  if (CAMPOS_DINERO.has(campo)) return pesos(String(valor));
  return String(valor);
}
