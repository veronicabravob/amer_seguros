/** HU-008 — módulo del API de clientes y utilidades de presentación. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  claseDeEstado,
  clasesDeTipo,
  iniciales,
  listarClientes,
  paginasVisibles,
  puedeCambiarEstadoCliente,
  puedeEditarClientes,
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
    await listarClientes({ q: '  andina ', estado: 'Cliente', tipo: 'Empresa', ciudad: 'Duitama', pagina: 2 });
    await listarClientes({ q: '   ', ciudad: '' });

    expect(llamada(0)[0]).toBe('/api/clientes?q=andina&estado=Cliente&tipo=Empresa&ciudad=Duitama&pagina=2');
    expect(llamada(1)[0]).toBe('/api/clientes');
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

describe('permisos (espejo de apps/clientes/permisos.py)', () => {
  it('editar: administrador, asesor y recepción', () => {
    expect(puedeEditarClientes('Administrador')).toBe(true);
    expect(puedeEditarClientes('Asesor comercial')).toBe(true);
    expect(puedeEditarClientes('Recepción')).toBe(true);
    expect(puedeEditarClientes('Cobros')).toBe(false);
    expect(puedeEditarClientes(undefined)).toBe(false);
  });

  it('cambiar estado: administrador y asesor', () => {
    expect(puedeCambiarEstadoCliente('Administrador')).toBe(true);
    expect(puedeCambiarEstadoCliente('Asesor comercial')).toBe(true);
    expect(puedeCambiarEstadoCliente('Recepción')).toBe(false);
    expect(puedeCambiarEstadoCliente(undefined)).toBe(false);
  });
});
