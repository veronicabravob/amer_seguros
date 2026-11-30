/** Utilidades de las pruebas E2E de Comisiones por cobrar (HU-036). Datos sintéticos. */

import { expect, type Page } from '@playwright/test';
import { llamarApi } from './catalogos';
import { masDias } from './expediente';
import type { PagoApi } from './giros';
import { enLaBaseDePruebas } from './sesion';

/**
 * Fija la comisión de la agencia de una póliza (la liquidación no pasa por el asistente): la
 * bruta y la neta (bruta − retenciones de la aseguradora, HU-015).
 */
export function fijarComision(polizaId: number, bruta: number, neta: number): void {
  enLaBaseDePruebas(
    [
      'from decimal import Decimal',
      'from apps.polizas.models import Poliza',
      `Poliza.objects.filter(pk=${polizaId}).update(valor_comision=Decimal("${bruta}"), comision_neta=Decimal("${neta}"))`,
      'print("ok")',
    ].join('\n'),
  );
}

/** Un pago con fecha (hace `dias` días), recibido por AMER o por la aseguradora directo. */
export async function pagarEl(
  page: Page,
  polizaId: number,
  valor: number,
  dias: number,
  recibidoPor: 'amer' | 'aseguradora' = 'aseguradora',
): Promise<PagoApi> {
  const { estado, cuerpo } = await llamarApi<PagoApi>(page, 'POST', `/polizas/${polizaId}/pagos`, {
    valor: String(valor),
    fecha: masDias(-dias),
    recibido_por: recibidoPor,
    medio: recibidoPor === 'amer' ? 'efectivo' : 'link_aseguradora',
  });
  expect(estado, JSON.stringify(cuerpo)).toBe(201);
  return cuerpo;
}

export type PagoComisionApi = { id: number; numero: string; valor: string };

/** Registra por el API un pago de comisiones de todo lo pendiente de la aseguradora. */
export async function cobrarTodo(page: Page, aseguradoraId: number, referencia = 'CONS-E2E'): Promise<PagoComisionApi> {
  const { estado, cuerpo } = await llamarApi<PagoComisionApi>(page, 'POST', '/cobros/pagos-comision', {
    aseguradora_id: aseguradoraId,
    medio: 'transferencia',
    referencia,
    todo: true,
  });
  expect(estado, JSON.stringify(cuerpo)).toBe(201);
  return cuerpo;
}

type ComisionApi = { aseguradora_id: number; causada: string; cobrada: string; por_cobrar: string };

/** La fila del resumen de la aseguradora en el API, o `undefined` si no aparece. */
export async function comisionPorApi(page: Page, aseguradoraId: number): Promise<ComisionApi | undefined> {
  const { cuerpo } = await llamarApi<{ resultados: ComisionApi[] }>(page, 'GET', '/cobros/comisiones-por-cobrar');
  return cuerpo.resultados.find((r) => r.aseguradora_id === aseguradoraId);
}
