/** Utilidades de las pruebas E2E del expediente de la póliza (E9: HU-027 … HU-030). */

import { expect, type Page } from '@playwright/test';
import { llamarApi } from './catalogos';
import { crearClientePorApi, idDePoliza, numeroUnico } from './polizas';

export type DetalleApi = {
  id: number;
  numero: string;
  fecha_inicio: string;
  fecha_fin: string;
  estado: string;
  contadores: { anexos: number; archivos: number; siniestros: number };
  liquidacion: Record<string, string | null>;
};

const iso = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

/** Hoy ± `dias`, en ISO (`YYYY-MM-DD`). */
export const masDias = (dias: number, desde = new Date()) => {
  const d = new Date(desde);
  d.setDate(d.getDate() + dias);
  return iso(d);
};

/** Texto de la pantalla: "$ 14.880.000" → 14880000 */
export const pesos = (texto: string | null) => Number((texto ?? '').replace(/[^\d]/g, ''));

/** Decimal del API: "1190000.00" → 1190000 */
export const valor = (decimal: string | null | undefined) => Math.round(Number(decimal ?? 0));

/**
 * Emite por el API una póliza vigente con la sesión de la página (Técnico, Cobros o
 * administradora; HU-049: el asesor comercial ya no emite), con la configuración de la
 * 994-0024-14 de la semilla (Berkley · Cumplimiento). Sin `vendedor_id`, asigna el primer vendedor
 * que el API le ofrece (el propio, si la cuenta tiene uno enlazado).
 */
export async function emitirPolizaPropia(
  page: Page,
  extra: Record<string, unknown> = {},
): Promise<DetalleApi> {
  const origen = await idDePoliza(page, '994-0024-14');
  const { cuerpo: config } = await llamarApi<{ ramo_id: number; aseguradora_id: number }>(
    page,
    'GET',
    `/polizas/${origen}`,
  );
  const { cuerpo: vendedores } = await llamarApi<{ id: number }[]>(page, 'GET', '/polizas/vendedores');
  const { estado, cuerpo } = await llamarApi<DetalleApi>(page, 'POST', '/polizas', {
    vendedor_id: vendedores[0]?.id,
    numero: numeroUnico('EXP'),
    cliente_id: await crearClientePorApi(page),
    aseguradora_id: config.aseguradora_id,
    ramo_id: config.ramo_id,
    fecha_inicio: masDias(-30),
    fecha_expedicion: masDias(-30), // HU-051: obligatoria
    fecha_fin: masDias(300),
    riesgo: 'Contrato del expediente',
    prima_neta: '1000000',
    valor_asegurado: '50000000',
    ...extra,
  });
  expect(estado, JSON.stringify(cuerpo)).toBe(201);
  return cuerpo;
}

/** `GET /api/polizas/{id}` con la sesión de la página. */
export async function detallePorApi(page: Page, id: number): Promise<DetalleApi> {
  const { estado, cuerpo } = await llamarApi<DetalleApi>(page, 'GET', `/polizas/${id}`);
  expect(estado).toBe(200);
  return cuerpo;
}

/** Abre una pestaña del detalle de la póliza ya cargado. */
export async function abrirPestana(page: Page, clave: string) {
  await page.getByTestId(`tab-${clave}`).click();
  await expect(page.getByTestId(`tab-${clave}`)).toHaveClass(/\bon\b/);
}
