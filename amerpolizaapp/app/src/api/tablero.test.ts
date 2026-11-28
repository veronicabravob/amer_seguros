/** HU-021 — módulo del API del tablero y formatos de los indicadores. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { obtenerAtencion, obtenerCarteraRamo, obtenerKpis, obtenerProduccion, rutaVerTodo } from './tablero';
import { alturaBarra, millones, variacionClase, variacionTexto } from '../data/helpers';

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

describe('HU-022 · bandeja', () => {
  it('consulta GET /api/dashboard/atencion', async () => {
    await obtenerAtencion();
    expect(url()).toBe('/api/dashboard/atencion');
  });

  it('CA-6 "Ver todo" con el chip del API o el listado completo', () => {
    expect(rutaVerTodo('vencida')).toBe('/polizas?estado=vencida');
    expect(rutaVerTodo('por_vencer')).toBe('/polizas?estado=por_vencer');
    expect(rutaVerTodo(null)).toBe('/polizas');
    expect(rutaVerTodo(undefined)).toBe('/polizas');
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

describe('HU-023 · producción y cartera', () => {
  it('consulta la serie de seis meses y la cartera por ramo', async () => {
    await obtenerProduccion();
    await obtenerProduccion(12);
    await obtenerCarteraRamo();
    expect(url(0)).toBe('/api/dashboard/produccion?meses=6');
    expect(url(1)).toBe('/api/dashboard/produccion?meses=12');
    expect(url(2)).toBe('/api/dashboard/cartera-ramo');
  });

  it.each([
    [18, 18, '100%'],
    [9, 18, '50%'],
    [0, 18, '0%'],
    [0, 0, '0%'],
    [5, 0, '0%'],
  ])('CA-4 alturaBarra(%s, %s) = %s', (valor, mayor, esperado) => {
    expect(alturaBarra(valor, mayor)).toBe(esperado);
  });
});
