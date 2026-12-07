/** Llamadas de ramos y subramos (HU-005). */

import { pedir } from './client';
import type { RamoPrincipal } from './parametros';

/**
 * Ramos principales (líneas de negocio): catálogo configurable desde HU-005 D13. El formulario
 * de ramo sólo ofrece los activos (`activo: true`).
 */
export function listarRamosPrincipales(
  filtros: { activo?: boolean } = {},
  signal?: AbortSignal,
): Promise<RamoPrincipal[]> {
  return pedir<RamoPrincipal[]>('/parametros/ramos-principales', {
    query: { activo: filtros.activo },
    signal,
  });
}

/** Porcentajes y dinero viajan como texto decimal (`"15.00"`), nunca como `float`. */
export type Comision = {
  aseguradora_id: number;
  aseguradora_nombre: string;
  aseguradora_pct_iva: string;
  aseguradora_activa: boolean;
  /** `null` para los perfiles sin `comisiones.ver` (HU-020 RN-2). */
  pct: string | null;
  gastos_defecto: string | null;
};

export type Ramo = {
  id: number;
  ramo_principal_id: number;
  /** Nombre del ramo principal (la forma de texto que ya mostraban listado y pólizas). */
  ramo_principal: string;
  subramo: string;
  calcular_iva_gastos: boolean;
  /** HU-015 CA-2: un ramo exento liquida con IVA cero. */
  aplica_iva: boolean;
  mostrar_mapa_oportunidad: boolean;
  activo: boolean;
  creado_en: string;
  comisiones: Comision[];
  aseguradora_principal: string | null;
  adicionales: number;
  /** HU-050 D2: línea de vehículos: los riesgos de la colectiva llevan placa. */
  riesgos_con_placa?: boolean;
};

/** HU-049 D5: sin `comisiones.ver` sólo se envía la aseguradora; el API conserva el porcentaje y los gastos. */
export type ComisionEntrada = { aseguradora_id: number; pct?: string; gastos_defecto?: string };

export type RamoEntrada = {
  ramo_principal_id: number;
  subramo: string;
  calcular_iva_gastos: boolean;
  aplica_iva: boolean;
  mostrar_mapa_oportunidad: boolean;
  comisiones: ComisionEntrada[];
};

export function listarRamos(
  filtros: { q?: string; activo?: boolean } = {},
  signal?: AbortSignal,
): Promise<Ramo[]> {
  const q = filtros.q?.trim();
  return pedir<Ramo[]>('/ramos', {
    query: { q: q === '' ? undefined : q, activo: filtros.activo },
    signal,
  });
}

export function obtenerRamo(id: number, signal?: AbortSignal): Promise<Ramo> {
  return pedir<Ramo>(`/ramos/${id}`, { signal });
}

export function crearRamo(datos: RamoEntrada): Promise<Ramo> {
  return pedir<Ramo>('/ramos', { metodo: 'POST', cuerpo: datos });
}

export function actualizarRamo(id: number, datos: RamoEntrada): Promise<Ramo> {
  return pedir<Ramo>(`/ramos/${id}`, { metodo: 'PUT', cuerpo: datos });
}

export function cambiarEstadoRamo(id: number, activo: boolean): Promise<Ramo> {
  return pedir<Ramo>(`/ramos/${id}/estado`, { metodo: 'PATCH', cuerpo: { activo } });
}

export function eliminarRamo(id: number): Promise<void> {
  return pedir<void>(`/ramos/${id}`, { metodo: 'DELETE' });
}

const MESES = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic'];

/** "10 Nov 2026": el formato de fecha que ya usaba el prototipo en los catálogos. */
export function fechaCorta(iso: string): string {
  const fecha = new Date(iso);
  if (Number.isNaN(fecha.getTime())) return '';
  const dia = String(fecha.getDate()).padStart(2, '0');
  return `${dia} ${MESES[fecha.getMonth()]} ${fecha.getFullYear()}`;
}
