/** Utilidades de las pruebas E2E de Por pagar a aseguradoras (HU-035). Datos sintéticos. */

import { expect, type Page } from '@playwright/test';
import { llamarApi, nitNuevo, nombreUnico } from './catalogos';
import { masDias } from './expediente';
import { enLaBaseDePruebas } from './sesion';

export type AseguradoraGiros = { id: number; nombre: string };

/**
 * Una aseguradora nueva para la prueba: así sus saldos no se mezclan con los pagos que dejan
 * otras pruebas de la corrida en las aseguradoras de la semilla.
 */
export function aseguradoraParaGiros(giraNeto = false): AseguradoraGiros {
  const nombre = nombreUnico('Seguros Giro');
  const id = Number(
    enLaBaseDePruebas(
      [
        'from apps.catalogos.models import Aseguradora',
        `a = Aseguradora.objects.create(nombre="${nombre}", nit="${nitNuevo().formateado}",`,
        `    cuenta_bancaria="Banco Ficticio 000-111", gira_neto=${giraNeto ? 'True' : 'False'})`,
        'print(a.pk)',
      ].join('\n'),
    ),
  );
  return { id, nombre };
}

/** Fija la comisión neta de la agencia de una póliza (la liquidación no pasa por el asistente). */
export function fijarComisionNeta(polizaId: number, valor: number): void {
  enLaBaseDePruebas(
    [
      'from decimal import Decimal',
      'from apps.polizas.models import Poliza',
      `Poliza.objects.filter(pk=${polizaId}).update(comision_neta=Decimal("${valor}"))`,
      'print("ok")',
    ].join('\n'),
  );
}

/**
 * HU-039 D2: lo «Pagado en el sistema anterior» es un pago `sin_dato` aplicado a las cuotas (la
 * combinación que ningún usuario puede crear desde la aplicación).
 */
export function pagoDelSistemaAnterior(polizaId: number, valor: number): void {
  enLaBaseDePruebas(
    [
      'from decimal import Decimal',
      'from django.utils import timezone',
      'from apps.polizas import cuotas',
      'from apps.polizas.models import PagoCobro',
      `pago = PagoCobro.objects.create(poliza_id=${polizaId}, valor=Decimal("${valor}"),`,
      '    fecha=timezone.localdate(), recibido_por="sin_dato", medio="otro",',
      '    referencia="Pagado en el sistema anterior")',
      'cuotas.aplicar(pago, pago.valor)',
      'print("ok")',
    ].join('\n'),
  );
}

export type PagoApi = { id: number; recibo_id: number | null; recibo_numero: string | null };

/** Un pago recibido por AMER (con su recibo) o por la aseguradora directo. */
export async function pagar(
  page: Page,
  polizaId: number,
  valor: number,
  recibidoPor: 'amer' | 'aseguradora' = 'amer',
): Promise<PagoApi> {
  const { estado, cuerpo } = await llamarApi<PagoApi>(page, 'POST', `/polizas/${polizaId}/pagos`, {
    valor: String(valor),
    fecha: masDias(0),
    recibido_por: recibidoPor,
    medio: recibidoPor === 'amer' ? 'efectivo' : 'link_aseguradora',
  });
  expect(estado, JSON.stringify(cuerpo)).toBe(201);
  return cuerpo;
}

export type GiroApi = { id: number; numero: string; valor: string };

/** Gira todo lo pendiente a la aseguradora por el API. */
export async function girarTodo(page: Page, aseguradoraId: number, referencia = 'TRF-E2E'): Promise<GiroApi> {
  const { estado, cuerpo } = await llamarApi<GiroApi>(page, 'POST', '/cobros/giros', {
    aseguradora_id: aseguradoraId,
    medio: 'transferencia',
    referencia,
    todo: true,
  });
  expect(estado, JSON.stringify(cuerpo)).toBe(201);
  return cuerpo;
}

/** ¿La página cabe a lo ancho, sin desplazamiento horizontal? */
export async function sinDesplazamientoHorizontal(page: Page): Promise<void> {
  const desborde = await page.evaluate(() => {
    const contenido = document.querySelector('.content') ?? document.documentElement;
    return contenido.scrollWidth - contenido.clientWidth;
  });
  expect(desborde).toBeLessThanOrEqual(1);
}
