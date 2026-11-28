/** Comisión del vendedor por póliza y consulta por periodo (HU-018). Sólo con `comisiones.ver`. */

import { pedir } from './client';

/** Valores congelados al emitir, en texto decimal ("60000.00"). */
export type ComisionVendedorCampos = {
  base: string;
  base_texto: string;
  anio: number;
  valor_base: string;
  pct_comision: string;
  valor_comision: string;
  pct_retencion: string;
  valor_retencion: string;
  pct_retencion_ica: string;
  valor_retencion_ica: string;
  pct_iva: string;
  valor_iva: string;
  neto: string;
  total_pagar: string;
};

export type ComisionPoliza = ComisionVendedorCampos & {
  poliza_id: number;
  numero: string;
  agencia: { pct_comision: string; valor_comision: string; retenciones: string; comision_neta: string };
  vendedor: { id: number; nombre: string; es_agencia: boolean } | null;
  sin_vendedor: boolean;
  excede_agencia: boolean;
};

export type FilaComision = ComisionVendedorCampos & {
  id: number;
  numero: string;
  cliente: string;
  fecha_expedicion: string | null;
  estado: string;
  renovacion: boolean;
  comision_agencia: string;
};

export type ConsultaPeriodo = {
  vendedor: { id: number; nombre: string };
  desde: string;
  hasta: string;
  polizas: FilaComision[];
  cantidad: number;
  totales: {
    valor_comision: string;
    valor_retencion: string;
    valor_retencion_ica: string;
    valor_iva: string;
    neto: string;
    total_pagar: string;
  };
};

export function comisionDePoliza(id: number, signal?: AbortSignal): Promise<ComisionPoliza> {
  return pedir<ComisionPoliza>(`/polizas/${id}/comision`, { signal });
}

export function consultarPeriodo(
  filtros: { vendedor: number; desde: string; hasta: string },
  signal?: AbortSignal,
): Promise<ConsultaPeriodo> {
  return pedir<ConsultaPeriodo>('/comisiones', { query: filtros, signal });
}

/** Primer día del mes de `hoy` y `hoy`, en ISO (aaaa-mm-dd): el periodo que se propone. */
export function periodoDelMes(hoy: Date = new Date()): { desde: string; hasta: string } {
  const iso = (d: Date) =>
    `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  return { desde: iso(new Date(hoy.getFullYear(), hoy.getMonth(), 1)), hasta: iso(hoy) };
}

/** Suma de retenciones del vendedor (retención + ICA). */
export function retencionesVendedor(c: ComisionVendedorCampos): number {
  return Number(c.valor_retencion) + Number(c.valor_retencion_ica);
}
