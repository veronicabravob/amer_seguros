/**
 * HU-050 — riesgos de la póliza colectiva: lo que se captura en el asistente (paso 2) y las
 * llamadas de la pestaña «Riesgos» del detalle. El backend vuelve a validar todo.
 */

import { descargar, pedir } from './client';
import { guardarArchivo } from './exportar';
import type { ArchivoPoliza } from './expediente';

/** Un riesgo tal como se escribe en el asistente: todo en texto. */
export type RiesgoFormulario = {
  fecha_ingreso: string;
  placa: string;
  nombre_asegurado: string;
  numero_identificacion: string;
  /** Pesos, sólo dígitos. */
  prima_neta: string;
};

export type CampoRiesgo = keyof RiesgoFormulario;

export const MENSAJE_OBLIGATORIO = 'Este campo es obligatorio';
export const MENSAJE_SIN_RIESGOS = 'Agrega al menos un riesgo (vehículo) a la póliza colectiva';
export const MENSAJE_PLACA = 'La placa debe tener de 5 a 8 letras o números (p. ej. ABC123)';
export const MENSAJE_IDENTIFICACION = 'Usa sólo letras, números, puntos o guiones';
export const MENSAJE_PRIMA = 'La prima debe ser mayor que cero';
export const MENSAJE_FECHA_FUERA = 'La fecha de ingreso debe estar dentro de la vigencia';

export function riesgoVacio(fechaIngreso = ''): RiesgoFormulario {
  return { fecha_ingreso: fechaIngreso, placa: '', nombre_asegurado: '', numero_identificacion: '', prima_neta: '' };
}

/** RN-2: mayúsculas y sólo letras y números (`abc-12 3` → `ABC123`), igual que el backend. */
export function normalizarPlaca(placa: string): string {
  return placa
    .normalize('NFKD')
    .replace(/[̀-ͯ]/g, '')
    .toUpperCase()
    .replace(/[^A-Z0-9]/g, '');
}

/** Clave del error de un campo de un riesgo: `riesgos[2].placa` (la misma ruta del API). */
export const claveError = (indice: number, campo: CampoRiesgo) => `riesgos[${indice}].${campo}`;

/** Suma de las primas (pesos enteros). */
export function sumaPrimas(riesgos: readonly { prima_neta: string }[]): number {
  return riesgos.reduce((total, r) => total + (Number(r.prima_neta) || 0), 0);
}

const vacio = (texto: string) => texto.trim() === '';

/**
 * CA-3: errores de los riesgos con la ruta del API. `conPlaca` exige placa (ramo de vehículos) y
 * al menos un riesgo; `inicio`/`fin` (ISO) acotan la fecha de ingreso.
 */
export function validarRiesgos(
  riesgos: readonly RiesgoFormulario[],
  opciones: { conPlaca: boolean; inicio?: string; fin?: string },
): Record<string, string> {
  const e: Record<string, string> = {};
  if (opciones.conPlaca && riesgos.length === 0) e.riesgos = MENSAJE_SIN_RIESGOS;
  const vistas = new Set<string>();
  riesgos.forEach((r, i) => {
    if (vacio(r.fecha_ingreso)) e[claveError(i, 'fecha_ingreso')] = MENSAJE_OBLIGATORIO;
    else if (opciones.inicio && opciones.fin && (r.fecha_ingreso < opciones.inicio || r.fecha_ingreso > opciones.fin)) {
      e[claveError(i, 'fecha_ingreso')] = MENSAJE_FECHA_FUERA;
    }
    if (opciones.conPlaca) {
      const placa = normalizarPlaca(r.placa);
      if (placa === '') e[claveError(i, 'placa')] = MENSAJE_OBLIGATORIO;
      else if (placa.length < 5 || placa.length > 8) e[claveError(i, 'placa')] = MENSAJE_PLACA;
      else if (vistas.has(placa)) e[claveError(i, 'placa')] = `La placa ${placa} ya está en otro riesgo de la póliza`;
      vistas.add(placa);
    }
    if (vacio(r.nombre_asegurado)) e[claveError(i, 'nombre_asegurado')] = MENSAJE_OBLIGATORIO;
    const identificacion = r.numero_identificacion.replace(/\s/g, '');
    if (identificacion === '') e[claveError(i, 'numero_identificacion')] = MENSAJE_OBLIGATORIO;
    else if (!/^[0-9A-Za-z.-]+$/.test(identificacion)) e[claveError(i, 'numero_identificacion')] = MENSAJE_IDENTIFICACION;
    if (vacio(r.prima_neta)) e[claveError(i, 'prima_neta')] = MENSAJE_OBLIGATORIO;
    else if (!(Number(r.prima_neta) > 0)) e[claveError(i, 'prima_neta')] = MENSAJE_PRIMA;
  });
  return e;
}

/** El riesgo como viaja al API (la placa sólo en ramos de vehículos). */
export function cuerpoDeRiesgo(r: RiesgoFormulario, conPlaca: boolean) {
  return {
    fecha_ingreso: r.fecha_ingreso.trim() === '' ? null : r.fecha_ingreso,
    placa: conPlaca ? r.placa.trim() : '',
    nombre_asegurado: r.nombre_asegurado.trim(),
    numero_identificacion: r.numero_identificacion.trim(),
    prima_neta: r.prima_neta.trim() === '' ? null : r.prima_neta.trim(),
  };
}

/** Un riesgo recuperado de un borrador (lo que no sea texto se descarta). */
export function riesgosDeBorrador(valor: unknown): RiesgoFormulario[] {
  if (!Array.isArray(valor)) return [];
  return valor
    .filter((r): r is Record<string, unknown> => typeof r === 'object' && r !== null)
    .map((r) => {
      const texto = (clave: CampoRiesgo) => (typeof r[clave] === 'string' ? (r[clave] as string) : '');
      return {
        fecha_ingreso: texto('fecha_ingreso'),
        placa: texto('placa'),
        nombre_asegurado: texto('nombre_asegurado'),
        numero_identificacion: texto('numero_identificacion'),
        prima_neta: texto('prima_neta'),
      };
    });
}

// --- pestaña «Riesgos» (CA-6 … CA-11) -------------------------------------------------------

export type EstadoRiesgo = 'Activo' | 'Retirado';
export type FiltroRiesgos = 'activos' | 'retirados' | 'todos';

export type Riesgo = {
  id: number;
  poliza_id: number;
  fecha_ingreso: string;
  placa: string;
  nombre_asegurado: string;
  numero_identificacion: string;
  prima_neta: string;
  estado: EstadoRiesgo;
  fecha_retiro: string | null;
  observacion_retiro: string;
  registrado_por: string | null;
  retirado_por: string | null;
  tarjeta: { id: number; nombre: string } | null;
};

export type RiesgosPoliza = {
  con_placa: boolean;
  resultados: Riesgo[];
  conteos: { activos: number; retirados: number; todos: number };
  total_prima_activos: string;
};

const consulta = (estado: FiltroRiesgos, q: string) => ({ estado, q: q.trim() === '' ? undefined : q.trim() });

export function listarRiesgos(
  polizaId: number,
  estado: FiltroRiesgos,
  q: string,
  signal?: AbortSignal,
): Promise<RiesgosPoliza> {
  return pedir<RiesgosPoliza>(`/polizas/${polizaId}/riesgos`, { query: consulta(estado, q), signal });
}

export function agregarRiesgo(polizaId: number, riesgo: RiesgoFormulario, conPlaca: boolean): Promise<Riesgo> {
  return pedir<Riesgo>(`/polizas/${polizaId}/riesgos`, { metodo: 'POST', cuerpo: cuerpoDeRiesgo(riesgo, conPlaca) });
}

export function retirarRiesgo(id: number, entrada: { fecha_retiro: string; observacion: string }): Promise<Riesgo> {
  return pedir<Riesgo>(`/riesgos/${id}/retirar`, {
    metodo: 'POST',
    cuerpo: { fecha_retiro: entrada.fecha_retiro === '' ? null : entrada.fecha_retiro, observacion: entrada.observacion },
  });
}

/** CA-10: multipart con `archivo`; queda como archivo de la póliza (tipo tarjeta de propiedad). */
export function subirTarjeta(id: number, archivo: File): Promise<ArchivoPoliza> {
  const formulario = new FormData();
  formulario.append('archivo', archivo);
  return pedir<ArchivoPoliza>(`/riesgos/${id}/tarjeta`, { metodo: 'POST', cuerpo: formulario });
}

/** CA-11: el Excel con el filtro de la pestaña. */
export async function descargarRiesgos(polizaId: number, estado: FiltroRiesgos, q: string): Promise<string> {
  const archivo = await descargar(`/polizas/${polizaId}/riesgos/exportar`, { query: consulta(estado, q) });
  const nombre = archivo.nombre ?? `riesgos-${polizaId}.xlsx`;
  guardarArchivo(archivo.blob, nombre);
  return nombre;
}
