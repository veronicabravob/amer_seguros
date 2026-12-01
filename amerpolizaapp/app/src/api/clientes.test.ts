/** HU-008 — módulo del API de clientes y utilidades de presentación. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  claseDeEstado,
  escribirListadoClientes,
  leerListadoClientes,
  clasesDeTipo,
  iniciales,
  listarClientes,
  paginasVisibles,
} from './clientes';

function respuesta(estado: number, cuerpo: unknown) {
  return { ok: estado >= 200 && estado < 300, status: estado, json: async () => cuerpo } as Response;
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(respuesta(200, {})));
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const llamada = (n = 0) => vi.mocked(fetch).mock.calls[n];

describe('listarClientes', () => {
  it('envía los filtros como parámetros y omite los vacíos', async () => {
    await listarClientes({
      q: '  andina ',
      estado: 'Cliente',
      tipo: { valores: ['Empresa'], excluir: false },
      ciudad: { valores: ['Duitama'], excluir: false },
      pagina: 2,
    });
    await listarClientes({ q: '   ', ciudad: { valores: [], excluir: false } });

    expect(llamada(0)[0]).toBe('/api/clientes?q=andina&estado=Cliente&tipo=Empresa&ciudad=Duitama&pagina=2');
    expect(llamada(1)[0]).toBe('/api/clientes');
  });

  it('HU-047 · varios valores con la clave repetida y la exclusión con _excluir', async () => {
    await listarClientes({
      estado: ['Cliente', 'Prospecto'],
      tipo: { valores: ['Consorcio'], excluir: true },
      ciudad: { valores: ['Bogotá, D.C.', 'Tunja'], excluir: false },
    });
    expect(decodeURIComponent(llamada(0)[0] as string).replace(/\+/g, ' ')).toBe(
      '/api/clientes?estado=Cliente&estado=Prospecto&tipo_excluir=Consorcio&ciudad=Bogotá, D.C.&ciudad=Tunja',
    );
  });
});

describe('HU-047 · filtros de clientes en la URL', () => {
  it('lee y escribe con la convención común', () => {
    const params = new URLSearchParams('q=ana&estado=Cliente&estado=raro&tipo_excluir=Consorcio&ciudad=Tunja&pagina=3');
    const e = leerListadoClientes(params);
    expect(e).toEqual({
      q: 'ana',
      estado: ['Cliente'],
      tipo: { valores: ['Consorcio'], excluir: true },
      ciudad: { valores: ['Tunja'], excluir: false },
      pagina: 3,
    });
    expect(escribirListadoClientes(e).toString()).toBe('q=ana&estado=Cliente&tipo_excluir=Consorcio&ciudad=Tunja&pagina=3');
  });
});

describe('CA-7 · iniciales del avatar', () => {
  it.each([
    ['Alberto Guzmán Latorre', 'AG'],
    ['Álvaro Salgado', 'ÁS'],
    ['andina construcciones sas', 'AC'],
    ['Consorcio Vial — Tunja', 'CV'],
    ['Mononimo', 'M'],
    ['  Doble   espacio ', 'DE'],
    ['', ''],
  ])('%s → %s', (nombre, esperado) => {
    expect(iniciales(nombre)).toBe(esperado);
  });
});

describe('clases por tipo y estado', () => {
  it('CA-7 · cada tipo tiene su etiqueta y su color de avatar', () => {
    expect(clasesDeTipo('Persona')).toEqual({ avatar: '', etiqueta: 'tp-per', texto: 'PERSONA' });
    expect(clasesDeTipo('Empresa')).toEqual({ avatar: 'emp', etiqueta: 'tp-emp', texto: 'EMPRESA' });
    expect(clasesDeTipo('Consorcio')).toEqual({ avatar: 'con', etiqueta: 'tp-con', texto: 'CONSORCIO' });
  });

  it('cada estado tiene su insignia', () => {
    expect(claseDeEstado('Cliente')).toBe('st-vigente');
    expect(claseDeEstado('Prospecto')).toBe('st-vencer');
    expect(claseDeEstado('Inactivo')).toBe('st-off');
  });
});

describe('paginasVisibles', () => {
  it('muestra como mucho cinco páginas alrededor de la actual', () => {
    expect(paginasVisibles(1, 1)).toEqual([1]);
    expect(paginasVisibles(1, 3)).toEqual([1, 2, 3]);
    expect(paginasVisibles(1, 10)).toEqual([1, 2, 3, 4, 5]);
    expect(paginasVisibles(6, 10)).toEqual([4, 5, 6, 7, 8]);
    expect(paginasVisibles(10, 10)).toEqual([6, 7, 8, 9, 10]);
  });
});
