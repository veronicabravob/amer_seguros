/** HU-035 — por pagar a aseguradoras y giros (`/api/cobros/por-pagar…`, `/api/cobros/giros…`). */

import { pedir } from './client';
import { enConsulta, type Seleccion } from '../components/filtros/seleccion';
import { montoDeEntrada } from './expediente';
import type { Opcion } from './cobros';

export type SaldoAseguradora = {
  aseguradora_id: number;
  aseguradora: string;
  nit: string;
  gira_neto: boolean;
  /** Aplicaciones de pagos recibidos por AMER, netas de reversos. */
  recibido: string;
  girado: string;
  /** Recibido − girado; negativo = saldo a favor de AMER. */
  saldo: string;
  a_favor: string;
  /** `null` sin `comisiones.ver` (HU-020 RN-2). */
  comision: string | null;
  neto: string;
  cuotas: number;
  desde: string | null;
};

export type PorPagar = {
  resultados: SaldoAseguradora[];
  totales: { recibido: string; girado: string; saldo: string; cuotas: number };
};

export type AseguradoraGiro = {
  id: number;
  nombre: string;
  nit: string;
  cuenta_bancaria: string;
  email: string;
  gira_neto: boolean;
};

export type CuotaPorGirar = {
  cuota_id: number;
  etiqueta: string;
  poliza_id: number;
  poliza_numero: string;
  cliente: string;
  documento: string;
  fecha_pago: string;
  recibos: string[];
  recibido: string;
  girado: string;
  /** Negativo: saldo a favor de AMER, se descuenta del giro. */
  pendiente: string;
  /** `null` sin `comisiones.ver` (HU-020 RN-2). */
  comision: string | null;
  /** Pendiente − comisión: lo que se gira de la cuota. */
  neto: string;
  a_favor: boolean;
};

export type DetallePorPagar = {
  aseguradora: AseguradoraGiro;
  cuotas: CuotaPorGirar[];
  totales: { por_girar: string; a_favor: string; saldo: string; comision: string | null; neto: string; cuotas: number };
  puede_girar: boolean;
};

export type MedioGiro = 'transferencia' | 'consignacion' | 'cheque' | 'efectivo' | 'otro';

export const MEDIOS_GIRO: { valor: MedioGiro; texto: string }[] = [
  { valor: 'transferencia', texto: 'Transferencia' },
  { valor: 'consignacion', texto: 'Consignación' },
  { valor: 'cheque', texto: 'Cheque' },
  { valor: 'efectivo', texto: 'Efectivo' },
  { valor: 'otro', texto: 'Otro' },
];

export type GiroFila = {
  id: number;
  /** "GA-000042". */
  numero: string;
  fecha: string;
  aseguradora_id: number;
  aseguradora: string;
  medio: MedioGiro;
  medio_texto: string;
  referencia: string;
  gira_neto: boolean;
  total_primas: string;
  /** `null` sin `comisiones.ver` (HU-020 RN-2). */
  total_comision: string | null;
  valor: string;
  estado: 'registrado' | 'anulado';
  estado_texto: string;
};

export type PaginaGiros = {
  resultados: GiroFila[];
  total: number;
  pagina: number;
  tam: number;
  paginas: number;
  aseguradoras: Opcion[];
};

export type CuotaGirada = {
  cuota_id: number;
  etiqueta: string;
  poliza_id: number;
  poliza_numero: string;
  cliente: string;
  documento: string;
  recibos: string[];
  valor: string;
  comision: string | null;
};

export type Giro = GiroFila & {
  observacion: string;
  aseguradora_detalle: AseguradoraGiro;
  registrado_por: string | null;
  registrado_en: string;
  motivo_anulacion: string;
  anulado_en: string | null;
  anulado_por: string | null;
  saldo_a_favor: string;
  cuotas: CuotaGirada[];
  puede_anular: boolean;
};

export type EntradaGiro = {
  aseguradora_id: number;
  fecha: string;
  medio: MedioGiro | '';
  referencia: string;
  observacion: string;
  todo: boolean;
  cuotas: { cuota_id: number; valor: string | null }[];
};

export function obtenerPorPagar(signal?: AbortSignal): Promise<PorPagar> {
  return pedir<PorPagar>('/cobros/por-pagar', { signal });
}

export function obtenerDetallePorPagar(aseguradoraId: number, signal?: AbortSignal): Promise<DetallePorPagar> {
  return pedir<DetallePorPagar>(`/cobros/por-pagar/${aseguradoraId}`, { signal });
}

export function registrarGiro(entrada: EntradaGiro): Promise<Giro> {
  return pedir<Giro>('/cobros/giros', { metodo: 'POST', cuerpo: { ...entrada, fecha: entrada.fecha || null } });
}

/** HU-047: una o varias aseguradoras, o todas menos (`aseguradora_excluir`). */
export function listarGiros(aseguradora: Seleccion, pagina: number, signal?: AbortSignal): Promise<PaginaGiros> {
  return pedir<PaginaGiros>('/cobros/giros', { query: { ...enConsulta('aseguradora', aseguradora), pagina }, signal });
}

export function obtenerGiro(id: number, signal?: AbortSignal): Promise<Giro> {
  return pedir<Giro>(`/cobros/giros/${id}`, { signal });
}

export function anularGiro(id: number, motivo: string): Promise<Giro> {
  return pedir<Giro>(`/cobros/giros/${id}/anular`, { metodo: 'POST', cuerpo: { motivo } });
}

/** Clase del badge del giro. */
export function claseDeGiro(estado: GiroFila['estado']): string {
  return estado === 'anulado' ? 'st-vencida' : 'st-vigente';
}

/**
 * Totales del giro que se va a registrar (D3, D4, D5): las cuotas elegidas por su valor, más los
 * saldos a favor (siempre se descuentan) y, si la aseguradora gira neto, la comisión proporcional
 * a lo elegido (sale del neto de cada cuota, que llega aunque el perfil no vea la comisión). El
 * servidor recalcula y manda; esto es la vista previa del modal.
 */
export function previsualizarGiro(
  cuotas: CuotaPorGirar[],
  seleccion: Record<number, string>,
  giraNeto: boolean,
): { seleccionado: number; aFavor: number; primas: number; comision: number; valor: number; cuotas: number } {
  let seleccionado = 0;
  let comision = 0;
  let aFavor = 0;
  let n = 0;
  for (const c of cuotas) {
    const pendiente = Number(c.pendiente);
    const comisionCuota = giraNeto ? pendiente - Number(c.neto) : 0;
    if (pendiente < 0) {
      aFavor += pendiente;
      comision += comisionCuota;
      continue;
    }
    if (!(c.cuota_id in seleccion)) continue;
    const valor = Number(seleccion[c.cuota_id]);
    if (!Number.isFinite(valor)) continue;
    n += 1;
    seleccionado += valor;
    if (pendiente > 0) comision += Math.round((comisionCuota * valor) / pendiente);
  }
  const primas = seleccionado + aFavor;
  return { seleccionado, aFavor, primas, comision, valor: primas - comision, cuotas: n };
}

/** ¿El valor escrito es mayor que cero y no mayor que el pendiente? */
export function valorValido(texto: string, pendiente: string): boolean {
  const monto = montoDeEntrada(texto);
  if (monto === null) return false;
  const n = Number(monto);
  return Number.isFinite(n) && n > 0 && n <= Number(pendiente) + 1e-9;
}
