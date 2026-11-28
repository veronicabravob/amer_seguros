/** HU-021 — módulo del API del tablero y formatos de los indicadores. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { obtenerKpis } from './tablero';
import { millones, variacionClase, variacionTexto } from '../data/helpers';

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

describe('obtenerKpis', () => {
  it('consulta GET /api/dashboard/kpis', async () => {
    await obtenerKpis();
    expect(url()).toBe('/api/dashboard/kpis');
  });
});

describe('HU-021 CA-5 · millones', () => {
  it.each([
    ['4812000000.00', '$4.812M'],
    ['171930000.00', '$171,9M'],
    [171960000, '$172M'],
    [1190000, '$1,2M'],
    [0, '$0M'],
    [null, '$0M'],
    ['no-numero', '$0M'],
  ])('%s → %s', (valor, esperado) => {
    expect(millones(valor)).toBe(esperado);
  });
});

describe('HU-021 CA-2/CA-3 · variación', () => {
  it.each([
    [4.2, '▲ 4,2%'],
    [-12.5, '▼ 12,5%'],
    [100, '▲ 100%'],
    [0, '= 0%'],
  ])('%s → %s', (valor, esperado) => {
    expect(variacionTexto(valor)).toBe(esperado);
  });

  it('sin variación no hay texto (nunca 0 %)', () => {
    expect(variacionTexto(null)).toBeNull();
    expect(variacionTexto(undefined)).toBeNull();
    expect(variacionTexto(Number.NaN)).toBeNull();
  });

  it('verde al alza, rojo a la baja', () => {
    expect(variacionClase(3)).toBe('up');
    expect(variacionClase(-3)).toBe('dn');
    expect(variacionClase(0)).toBe('');
  });
});
