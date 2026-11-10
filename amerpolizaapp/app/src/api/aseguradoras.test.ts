/** HU-004 — módulo del API de aseguradoras. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  ASEGURADORA_VACIA,
  actualizarAseguradora,
  cambiarEstadoAseguradora,
  crearAseguradora,
  erroresPorCampo,
  listarAseguradoras,
  obtenerAseguradora,
} from './aseguradoras';
import { ApiError } from './client';

function respuesta(estado: number, cuerpo: unknown) {
  return { ok: estado >= 200 && estado < 300, status: estado, json: async () => cuerpo } as Response;
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(respuesta(200, [])));
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const llamada = (n = 0) => vi.mocked(fetch).mock.calls[n];

describe('rutas', () => {
  it('lista con q y activa, sin q vacío', async () => {
    await listarAseguradoras({ q: '  allianz ', activa: true });
    await listarAseguradoras({ q: '   ' });

    expect(llamada(0)[0]).toBe('/api/aseguradoras?q=allianz&activa=true');
    expect(llamada(1)[0]).toBe('/api/aseguradoras');
  });

  it('obtiene por id', async () => {
    await obtenerAseguradora(7);

    expect(llamada()[0]).toBe('/api/aseguradoras/7');
  });

  it('crea con POST y el cuerpo completo', async () => {
    await crearAseguradora({ ...ASEGURADORA_VACIA, nombre: 'X', nit: '900.123.456-8' });

    expect(llamada()[1]).toMatchObject({ method: 'POST' });
    expect(JSON.parse(llamada()[1]!.body as string)).toMatchObject({
      nombre: 'X',
      pct_iva: '19.00',
    });
  });

  it('edita con PUT y cambia el estado con PATCH', async () => {
    await actualizarAseguradora(3, ASEGURADORA_VACIA);
    await cambiarEstadoAseguradora(3, false);

    expect(llamada(0)[0]).toBe('/api/aseguradoras/3');
    expect(llamada(0)[1]).toMatchObject({ method: 'PUT' });
    expect(llamada(1)[0]).toBe('/api/aseguradoras/3/estado');
    expect(llamada(1)[1]).toMatchObject({ method: 'PATCH', body: '{"activa":false}' });
  });
});

describe('erroresPorCampo', () => {
  it('409 con campo → mensaje en ese campo', () => {
    const error = new ApiError(409, {
      codigo: 'nit_duplicado',
      mensaje: 'Ya existe una aseguradora con este NIT',
      campo: 'nit',
    });

    expect(erroresPorCampo(error)).toEqual({ nit: 'Ya existe una aseguradora con este NIT' });
  });

  it('422 de esquema sin campo → cada loc del detalle', () => {
    const error = new ApiError(422, {
      codigo: 'entrada_invalida',
      mensaje: 'Revisa los datos enviados',
      detalle: [
        { loc: ['body', 'data', 'pct_iva'], msg: 'Input should be a valid decimal' },
        { loc: ['body', 'data', 'pct_iva'], msg: 'otro' },
        { loc: ['body'], msg: 'x' },
      ],
    });

    expect(erroresPorCampo(error)).toEqual({ pct_iva: 'Valor no válido' });
  });

  it('errores que no son de un campo → vacío', () => {
    expect(erroresPorCampo(new ApiError(403, { codigo: 'sin_permiso', mensaje: 'x' }))).toEqual({});
    expect(erroresPorCampo(new ApiError(422, { codigo: 'entrada_invalida', mensaje: 'x' }))).toEqual(
      {},
    );
    expect(erroresPorCampo(new Error('x'))).toEqual({});
  });
});
