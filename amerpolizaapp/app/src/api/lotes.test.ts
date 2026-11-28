/** HU-024 — `ejecutarLote` envía `{accion, ids}` al endpoint del módulo. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ejecutarLote } from './lotes';

function respuesta(estado: number, cuerpo: unknown) {
  return { ok: estado >= 200 && estado < 300, status: estado, json: async () => cuerpo } as Response;
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(respuesta(200, { procesados: 1 })));
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('ejecutarLote', () => {
  it('POST /api/<modulo>/acciones-masivas con la acción y los ids', async () => {
    const r = await ejecutarLote('polizas', 'enviar_aviso', [3, 5]);
    const [url, init] = vi.mocked(fetch).mock.calls[0];
    expect(String(url)).toBe('/api/polizas/acciones-masivas');
    expect(init?.method).toBe('POST');
    expect(JSON.parse(String(init?.body))).toEqual({ accion: 'enviar_aviso', ids: [3, 5] });
    expect(r).toEqual({ procesados: 1 });
  });

  it('usa la ruta de clientes', async () => {
    await ejecutarLote('clientes', 'x', [1]);
    expect(String(vi.mocked(fetch).mock.calls[0][0])).toBe('/api/clientes/acciones-masivas');
  });
});
