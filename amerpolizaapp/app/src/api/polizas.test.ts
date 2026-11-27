/** HU-012 — módulo del API de pólizas. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { listarPolizas } from './polizas';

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
    await listarPolizas({ q: ' 994-0024 ', estado: 'por_vencer', aseguradora: 3, ramo: 4, pagina: 2 });
    await listarPolizas({ q: '  ', estado: 'todas', aseguradora: null, ramo: null });
    await listarPolizas();

    expect(url(0)).toBe('/api/polizas?q=994-0024&estado=por_vencer&aseguradora=3&ramo=4&pagina=2');
    expect(url(1)).toBe('/api/polizas');
    expect(url(2)).toBe('/api/polizas');
  });
});
