/** HU-038 — módulo del API del tablero y formatos de sus textos. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  cierreAnterior,
  fechaLarga,
  marcasEje,
  nombreDeMes,
  obtenerResumen,
  periodoAnterior,
  rutaCompromiso,
  RUTAS_PARA_HOY,
} from './tablero';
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

describe('obtenerResumen', () => {
  it('consulta GET /api/dashboard/resumen', async () => {
    await obtenerResumen();
    expect(String(vi.mocked(fetch).mock.calls[0][0])).toBe('/api/dashboard/resumen');
  });
});

describe('D7 · enlaces de «Para hoy»', () => {
  it('llevan a los listados filtrados que ya existen', () => {
    expect(RUTAS_PARA_HOY.vencidas).toBe('/polizas?estado=vencida');
    expect(RUTAS_PARA_HOY.porVencer).toBe('/polizas?estado=por_vencer');
    expect(RUTAS_PARA_HOY.cuotasVencidas).toBe('/cobros?estado=vencida');
    expect(rutaCompromiso(42)).toBe('/polizas/42?tab=cobros');
  });
});

describe('D2 · textos de fechas', () => {
  it.each([
    ['2026-11-29', '1–29 oct'],
    ['2026-03-31', '1–28 feb'],
    ['2024-03-31', '1–29 feb'],
    ['2026-01-15', '1–15 dic'],
  ])('periodoAnterior(%s) = %s', (fecha, esperado) => {
    expect(periodoAnterior(fecha)).toBe(esperado);
  });

  it('cierre del mes anterior, fecha larga y nombre del mes', () => {
    expect(cierreAnterior('2026-01-10')).toBe('dic');
    expect(fechaLarga('2026-11-29')).toBe('29 de noviembre de 2026');
    expect(nombreDeMes('2026-04')).toBe('abril 2026');
  });
});

describe('D3 · marcas del eje', () => {
  it.each([
    [0, [0]],
    [893_945_307, [0, 500_000_000, 1_000_000_000]],
    [1_000_000_000, [0, 500_000_000, 1_000_000_000]],
    [280_000_000, [0, 100_000_000, 200_000_000, 300_000_000]],
    [7, [0, 5, 10]],
  ])('marcasEje(%s)', (mayor, esperado) => {
    expect(marcasEje(mayor)).toEqual(esperado);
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

describe('variación', () => {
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

describe('alturaBarra', () => {
  it.each([
    [18, 18, '100%'],
    [9, 18, '50%'],
    [0, 18, '0%'],
    [0, 0, '0%'],
    [5, 0, '0%'],
  ])('alturaBarra(%s, %s) = %s', (valor, mayor, esperado) => {
    expect(alturaBarra(valor, mayor)).toBe(esperado);
  });
});
