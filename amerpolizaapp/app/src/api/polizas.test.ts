/** HU-012 — módulo del API de pólizas. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { liquidarPoliza, listarPolizas, totalRetenciones, type Liquidacion } from './polizas';
import { fmt, pesos } from '../data/helpers';

function respuesta(estado: number, cuerpo: unknown) {
  return { ok: estado >= 200 && estado < 300, status: estado, json: async () => cuerpo } as Response;
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(respuesta(200, {})));
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const url = (n = 0) => String(vi.mocked(fetch).mock.calls[n][0]);

describe('listarPolizas', () => {
  it('envía los filtros y omite los vacíos y el chip "todas"', async () => {
    await listarPolizas({
      q: ' 994-0024 ',
      estado: 'por_vencer',
      aseguradora: { valores: [3], excluir: false },
      ramo: { valores: [4], excluir: false },
      pagina: 2,
    });
    await listarPolizas({ q: '  ', estado: 'todas', aseguradora: { valores: [], excluir: false } });
    await listarPolizas();
    await listarPolizas({ estado: ['vigente', 'nueva'], ramo: { valores: [4, 5], excluir: true } });

    expect(url(0)).toBe('/api/polizas?q=994-0024&estado=por_vencer&aseguradora=3&ramo=4&pagina=2');
    expect(url(1)).toBe('/api/polizas');
    expect(url(2)).toBe('/api/polizas');
    expect(url(3)).toBe('/api/polizas?estado=vigente&estado=nueva&ramo_excluir=4&ramo_excluir=5');
  });
});

describe('HU-015 · liquidación', () => {
  it('liquidarPoliza hace POST con la entrada', async () => {
    await liquidarPoliza({ ramo_id: 1, aseguradora_id: 2, prima: '1000000', modo: 'neta' });

    const [ruta, init] = vi.mocked(fetch).mock.calls[0];
    expect(ruta).toBe('/api/polizas/liquidar');
    expect(init?.method).toBe('POST');
    expect(JSON.parse(init?.body as string)).toEqual({ ramo_id: 1, aseguradora_id: 2, prima: '1000000', modo: 'neta' });
  });

  it('totalRetenciones suma las tres o es null si no se pueden ver', () => {
    const liq = {
      valor_retencion: '22000.00',
      valor_retencion_iva: '2000.00',
      valor_retencion_ica: '1940.00',
    } as Liquidacion;
    expect(totalRetenciones(liq)).toBe(25940);
    expect(totalRetenciones({ ...liq, valor_retencion_ica: null })).toBeNull();
  });

  it('CA-6 · pesos colombianos sin decimales y con separador de miles', () => {
    expect(fmt(14880000)).toBe('$ 14.880.000');
    expect(pesos('12504201.50')).toBe('$ 12.504.202');
    expect(pesos(null)).toBe('$ 0');
    expect(pesos('no es número')).toBe('$ 0');
  });
});
