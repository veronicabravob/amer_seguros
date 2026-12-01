/** Exportación de los listados (HU-025, design D2 y D8). */

import { descargar } from './client';
import { fechaIso } from './expediente';

export type ModuloExportable = 'polizas' | 'clientes';
export type FormatoExportacion = 'xlsx' | 'csv';

export type PedidoExportacion = {
  formato: FormatoExportacion;
  /** CA-2: si llega, sólo estos registros. */
  ids?: number[];
  /**
   * CA-1: los filtros del listado (los vacíos no viajan). HU-047: los de varios valores van como
   * lista, con la misma clave que en el listado (`ramo`, `ramo_excluir`…).
   */
  filtros?: Record<string, ValorFiltro>;
};

type ValorFiltro = string | number | (string | number)[] | null | undefined;

/** Quita los filtros vacíos (también las listas vacías) para que el backend no los reciba. */
/**
 * HU-042 D1/D2/D9: a qué fecha aplica el rango. Pólizas: expedición (por omisión) o inicio de
 * vigencia; clientes: fecha de alta.
 */
export type FechaRango = 'expedicion' | 'inicio' | 'alta';

/** HU-042: rango de fechas de la exportación (fechas ISO; vacío = sin extremo). */
export type RangoFechas = { desde: string; hasta: string; fecha: FechaRango };

export const SIN_RANGO: RangoFechas = { desde: '', hasta: '', fecha: 'expedicion' };

/** Las fechas que ofrece cada módulo; la primera es la de por omisión. */
export const FECHAS_RANGO: Record<ModuloExportable, { valor: FechaRango; etiqueta: string }[]> = {
  polizas: [
    { valor: 'expedicion', etiqueta: 'Fecha de expedición' },
    { valor: 'inicio', etiqueta: 'Inicio de vigencia' },
  ],
  clientes: [{ valor: 'alta', etiqueta: 'Fecha de alta del cliente' }],
};

/** El rango vacío de un módulo, con su fecha por omisión. */
export function rangoInicial(modulo: ModuloExportable): RangoFechas {
  return { ...SIN_RANGO, fecha: FECHAS_RANGO[modulo][0].valor };
}

const PALABRAS_FECHA: Record<FechaRango, string> = {
  expedicion: 'expedidas',
  inicio: 'con inicio de vigencia',
  alta: 'dados de alta',
};

export const MENSAJE_RANGO = 'La fecha inicial no puede ser posterior a la final';

/** ¿Tiene al menos un extremo? */
export function rangoActivo(rango: RangoFechas): boolean {
  return rango.desde !== '' || rango.hasta !== '';
}

/** D3: el error del rango, o `null` si es válido. Las fechas ISO se comparan como texto. */
export function errorRango(rango: RangoFechas): string | null {
  return rango.desde !== '' && rango.hasta !== '' && rango.desde > rango.hasta ? MENSAJE_RANGO : null;
}

/**
 * D7: el rango en palabras para el alcance del diálogo: "expedidas entre el 01/11/2026 y el
 * 30/11/2026", "con inicio de vigencia desde el 01/11/2026", "dados de alta hasta el…".
 * Fechas en dd/mm/aaaa (D8).
 * Vacío si no hay rango.
 */
export function textoRango(rango: RangoFechas): string {
  if (!rangoActivo(rango)) return '';
  const cual = PALABRAS_FECHA[rango.fecha];
  const { desde, hasta } = rango;
  if (desde !== '' && hasta !== '') {
    if (desde === hasta) return `${cual} el ${fechaIso(desde)}`;
    return `${cual} entre el ${fechaIso(desde)} y el ${fechaIso(hasta)}`;
  }
  if (desde !== '') return `${cual} desde el ${fechaIso(desde)}`;
  return `${cual} hasta el ${fechaIso(hasta)}`;
}

/** D1: el rango viaja dentro de los filtros; sin extremos no se envía. */
export function filtrosConRango(
  filtros: PedidoExportacion['filtros'] = {},
  rango: RangoFechas = SIN_RANGO,
): PedidoExportacion['filtros'] {
  if (!rangoActivo(rango)) return filtros;
  return { ...filtros, desde: rango.desde, hasta: rango.hasta, fecha: rango.fecha };
}

/** Quita los filtros vacíos para que el backend no los reciba. */
export function filtrosLimpios(
  filtros: PedidoExportacion['filtros'] = {},
): Record<string, string | number | (string | number)[]> {
  const limpios: Record<string, string | number | (string | number)[]> = {};
  for (const [clave, valor] of Object.entries(filtros)) {
    if (valor === undefined || valor === null) continue;
    if (Array.isArray(valor)) {
      if (valor.length > 0) limpios[clave] = valor;
      continue;
    }
    if (typeof valor === 'string' && valor.trim() === '') continue;
    limpios[clave] = typeof valor === 'string' ? valor.trim() : valor;
  }
  return limpios;
}

/** Guarda un archivo en el equipo con un enlace temporal. */
export function guardarArchivo(blob: Blob, nombre: string): void {
  const url = URL.createObjectURL(blob);
  const enlace = document.createElement('a');
  enlace.href = url;
  enlace.download = nombre;
  document.body.appendChild(enlace);
  enlace.click();
  enlace.remove();
  // Se libera después: algunos navegadores leen la URL tras el clic.
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

/**
 * `POST /api/exportar/<modulo>` y descarga del archivo. Devuelve el nombre y cuántos registros
 * trae. Sin registros el API responde 409 `exportacion_vacia` (CA-5) y lanza `ApiError`.
 */
export async function exportar(
  modulo: ModuloExportable,
  pedido: PedidoExportacion,
): Promise<{ nombre: string; registros: number }> {
  const cuerpo = {
    formato: pedido.formato,
    ids: pedido.ids && pedido.ids.length > 0 ? pedido.ids : undefined,
    filtros: filtrosLimpios(pedido.filtros),
  };
  const archivo = await descargar(`/exportar/${modulo}`, { metodo: 'POST', cuerpo });
  const nombre = archivo.nombre ?? `${modulo}.${pedido.formato}`;
  guardarArchivo(archivo.blob, nombre);
  return { nombre, registros: Number(archivo.encabezados.get('X-Total-Registros') ?? 0) };
}
