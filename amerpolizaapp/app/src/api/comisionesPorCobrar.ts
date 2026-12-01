/**
 * HU-036 — comisiones por cobrar a las aseguradoras y pagos de comisiones
 * (`/api/cobros/comisiones-por-cobrar…`, `/api/cobros/pagos-comision…`). Todo exige
 * `comisiones.cobrar` (sólo el Administrador, HU-020 RN-2); anular, `comisiones.anular`.
 */

import { pedir } from './client';
import { enConsulta, type Seleccion } from '../components/filtros/seleccion';
import type { Opcion } from './cobros';
import type { AseguradoraGiro, MedioGiro } from './giros';

export type ComisionAseguradora = {
  aseguradora_id: number;
  aseguradora: string;
  nit: string;
  gira_neto: boolean;
  /** Comisión neta causada por lo pagado (AMER y aseguradora directo). */
  causada: string;
  /** Pagos de comisiones + comisión retenida en giros netos. */
  cobrada: string;
  cobrada_giros: string;
  /** Causada − cobrada. */
  por_cobrar: string;
  /** Suma de las cuotas cobradas de más (≤ 0). */
  cobrado_de_mas: string;
  cuotas: number;
  desde: string | null;
};

export type ComisionesPorCobrar = {
  resultados: ComisionAseguradora[];
  totales: { causada: string; cobrada: string; cobrada_giros: string; por_cobrar: string; cuotas: number };
};

export type CuotaComision = {
  cuota_id: number;
  etiqueta: string;
  poliza_id: number;
  poliza_numero: string;
  cliente: string;
  documento: string;
  estado_poliza: string;
  fecha_pago: string | null;
  vias: string[];
  pagado: string;
  bruta: string;
  retenciones: string;
  causada: string;
  cobrada_pagos: string;
  cobrada_giros: string;
  cobrada: string;
  /** Negativo: cobrado de más, se descuenta del pago siguiente. */
  por_cobrar: string;
  cobrado_de_mas: boolean;
};

export type DetalleComisiones = {
  aseguradora: AseguradoraGiro;
  cuotas: CuotaComision[];
  totales: {
    causada: string;
    cobrada: string;
    cobrada_giros: string;
    por_cobrar: string;
    cobrado_de_mas: string;
    saldo: string;
    cuotas: number;
  };
  puede_registrar: boolean;
};

export type PagoComisionFila = {
  id: number;
  /** "PC-000042". */
  numero: string;
  fecha: string;
  aseguradora_id: number;
  aseguradora: string;
  medio: MedioGiro;
  medio_texto: string;
  referencia: string;
  valor: string;
  retenciones: string;
  estado: 'registrado' | 'anulado';
  estado_texto: string;
};

export type PaginaPagosComision = {
  resultados: PagoComisionFila[];
  total: number;
  pagina: number;
  tam: number;
  paginas: number;
  aseguradoras: Opcion[];
};

export type CuotaCobrada = {
  cuota_id: number;
  etiqueta: string;
  poliza_id: number;
  poliza_numero: string;
  cliente: string;
  documento: string;
  valor: string;
};

export type PagoComision = PagoComisionFila & {
  observacion: string;
  aseguradora_detalle: AseguradoraGiro;
  registrado_por: string | null;
  registrado_en: string;
  motivo_anulacion: string;
  anulado_en: string | null;
  anulado_por: string | null;
  cobrado_de_mas: string;
  cuotas: CuotaCobrada[];
  puede_anular: boolean;
};

export type EntradaPagoComision = {
  aseguradora_id: number;
  fecha: string;
  medio: MedioGiro | '';
  referencia: string;
  observacion: string;
  /** Monto del API ("1500") o null. */
  retenciones: string | null;
  todo: boolean;
  /** Con `todo`: lo recibido (se aplica de lo más antiguo a lo más nuevo); null = todo. */
  valor: string | null;
  cuotas: { cuota_id: number; valor: string | null }[];
};

export function obtenerComisionesPorCobrar(signal?: AbortSignal): Promise<ComisionesPorCobrar> {
  return pedir<ComisionesPorCobrar>('/cobros/comisiones-por-cobrar', { signal });
}

export function obtenerDetalleComisiones(aseguradoraId: number, saldadas: boolean, signal?: AbortSignal): Promise<DetalleComisiones> {
  return pedir<DetalleComisiones>(`/cobros/comisiones-por-cobrar/${aseguradoraId}`, {
    query: { saldadas: saldadas || undefined },
    signal,
  });
}

export function registrarPagoComision(entrada: EntradaPagoComision): Promise<PagoComision> {
  return pedir<PagoComision>('/cobros/pagos-comision', { metodo: 'POST', cuerpo: { ...entrada, fecha: entrada.fecha || null } });
}

/** HU-047: una o varias aseguradoras, o todas menos (`aseguradora_excluir`). */
export function listarPagosComision(aseguradora: Seleccion, pagina: number, signal?: AbortSignal): Promise<PaginaPagosComision> {
  return pedir<PaginaPagosComision>('/cobros/pagos-comision', { query: { ...enConsulta('aseguradora', aseguradora), pagina }, signal });
}

export function obtenerPagoComision(id: number, signal?: AbortSignal): Promise<PagoComision> {
  return pedir<PagoComision>(`/cobros/pagos-comision/${id}`, { signal });
}

export function anularPagoComision(id: number, motivo: string): Promise<PagoComision> {
  return pedir<PagoComision>(`/cobros/pagos-comision/${id}/anular`, { metodo: 'POST', cuerpo: { motivo } });
}

/**
 * Vista previa del pago (D4, D5): las cuotas elegidas por su valor, más lo cobrado de más (se
 * descuenta siempre). El servidor recalcula y manda.
 */
export function previsualizarPagoComision(
  cuotas: CuotaComision[],
  seleccion: Record<number, string>,
): { seleccionado: number; deMas: number; valor: number; cuotas: number } {
  let seleccionado = 0;
  let deMas = 0;
  let n = 0;
  for (const c of cuotas) {
    const pendiente = Number(c.por_cobrar);
    if (pendiente < 0) {
      deMas += pendiente;
      continue;
    }
    if (!(c.cuota_id in seleccion)) continue;
    const valor = Number(seleccion[c.cuota_id]);
    if (!Number.isFinite(valor)) continue;
    n += 1;
    seleccionado += valor;
  }
  return { seleccionado, deMas, valor: seleccionado + deMas, cuotas: n };
}
