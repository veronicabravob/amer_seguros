/** HU-025 — descarga de archivos y exportación. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError, descargar, nombreDeArchivo } from './client';
import {
  errorRango,
  exportar,
  filtrosConRango,
  filtrosLimpios,
  guardarArchivo,
  MENSAJE_RANGO,
  rangoActivo,
  rangoInicial,
  SIN_RANGO,
  textoRango,
  type RangoFechas,
} from './exportar';

function archivo(estado: number, encabezados: Record<string, string> = {}, cuerpo: unknown = 'datos') {
  return {
    ok: estado >= 200 && estado < 300,
    status: estado,
    headers: new Headers(encabezados),
    blob: async () => new Blob([String(cuerpo)]),
    json: async () => cuerpo,
  } as Response;
}

beforeEach(() => {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue(
      archivo(200, {
        'Content-Disposition': 'attachment; filename="polizas-2026-11-27.xlsx"',
        'X-Total-Registros': '12',
      }),
    ),
  );
  URL.createObjectURL = vi.fn(() => 'blob:x');
  URL.revokeObjectURL = vi.fn();
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('nombreDeArchivo', () => {
  it('CA-3 · lee el nombre de Content-Disposition', () => {
    expect(nombreDeArchivo('attachment; filename="polizas-2026-11-27.xlsx"')).toBe('polizas-2026-11-27.xlsx');
    expect(nombreDeArchivo('attachment; filename=clientes.csv')).toBe('clientes.csv');
    expect(nombreDeArchivo("attachment; filename*=UTF-8''p%C3%B3lizas.csv")).toBe('pólizas.csv');
    expect(nombreDeArchivo('attachment')).toBeNull();
    expect(nombreDeArchivo(null)).toBeNull();
  });
});

describe('descargar', () => {
  it('devuelve el contenido, el nombre y los encabezados', async () => {
    const r = await descargar('/exportar/polizas', { metodo: 'POST', cuerpo: {} });
    expect(r.nombre).toBe('polizas-2026-11-27.xlsx');
    expect(await r.blob.text()).toBe('datos');
    expect(r.encabezados.get('X-Total-Registros')).toBe('12');
  });

  it('CA-5 · un 409 llega como ApiError con su mensaje', async () => {
    vi.mocked(fetch).mockResolvedValue(
      archivo(409, {}, { codigo: 'exportacion_vacia', mensaje: 'No hay registros para exportar' }),
    );
    await expect(descargar('/exportar/polizas', { metodo: 'POST' })).rejects.toMatchObject({
      estado: 409,
      codigo: 'exportacion_vacia',
      message: 'No hay registros para exportar',
    });
    await expect(descargar('/x')).rejects.toBeInstanceOf(ApiError);
  });
});

describe('exportar', () => {
  it('CA-1 · envía el formato y los filtros sin los vacíos, y guarda el archivo', async () => {
    const clic = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
    const r = await exportar('polizas', {
      formato: 'csv',
      filtros: { q: ' sura ', estado: 'por_vencer', aseguradora: null, ramo: undefined, vacio: '' },
    });
    const [url, init] = vi.mocked(fetch).mock.calls[0];
    expect(String(url)).toBe('/api/exportar/polizas');
    expect(init?.method).toBe('POST');
    expect(JSON.parse(String(init?.body))).toEqual({ formato: 'csv', filtros: { q: 'sura', estado: 'por_vencer' } });
    expect(r).toEqual({ nombre: 'polizas-2026-11-27.xlsx', registros: 12 });
    expect(clic).toHaveBeenCalledTimes(1);
  });

  it('CA-2 · con ids exporta la selección', async () => {
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
    await exportar('clientes', { formato: 'xlsx', ids: [3, 4] });
    const [url, init] = vi.mocked(fetch).mock.calls[0];
    expect(String(url)).toBe('/api/exportar/clientes');
    expect(JSON.parse(String(init?.body))).toEqual({ formato: 'xlsx', ids: [3, 4], filtros: {} });
  });

  it('sin nombre del backend usa módulo y formato; sin total, 0', async () => {
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
    vi.mocked(fetch).mockResolvedValue(archivo(200));
    expect(await exportar('clientes', { formato: 'csv', ids: [] })).toEqual({ nombre: 'clientes.csv', registros: 0 });
  });

  it('filtrosLimpios sin argumento', () => {
    expect(filtrosLimpios()).toEqual({});
  });

  it('HU-047 · filtrosLimpios conserva las listas con valores y quita las vacías', () => {
    expect(filtrosLimpios({ estado: ['vigente', 'vencida'], ramo: [], ramo_excluir: [4], q: '  ' })).toEqual({
      estado: ['vigente', 'vencida'],
      ramo_excluir: [4],
    });
  });

  it('guardarArchivo crea y libera el enlace temporal', () => {
    vi.useFakeTimers();
    const clic = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
      expect(this.download).toBe('a.csv');
      expect(this.href).toBe('blob:x');
    });
    guardarArchivo(new Blob(['x']), 'a.csv');
    expect(clic).toHaveBeenCalled();
    vi.runAllTimers();
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:x');
    expect(document.querySelector('a[download]')).toBeNull();
    vi.useRealTimers();
  });
});

describe('HU-042 · rango de fechas', () => {
  const NOV: RangoFechas = { desde: '2026-11-01', hasta: '2026-11-30', fecha: 'expedicion' };

  it('el rango en palabras con fechas dd/mm/aaaa', () => {
    expect(textoRango(NOV)).toBe('expedidas entre el 01/11/2026 y el 30/11/2026');
    expect(textoRango({ ...NOV, fecha: 'inicio', hasta: '' })).toBe('con inicio de vigencia desde el 01/11/2026');
    expect(textoRango({ ...NOV, desde: '' })).toBe('expedidas hasta el 30/11/2026');
    expect(textoRango({ ...NOV, hasta: '2026-11-01' })).toBe('expedidas el 01/11/2026');
    expect(textoRango(SIN_RANGO)).toBe('');
    expect(textoRango({ ...NOV, fecha: 'alta', desde: '' })).toBe('dados de alta hasta el 30/11/2026');
    expect(rangoInicial('clientes')).toEqual({ desde: '', hasta: '', fecha: 'alta' });
    expect(rangoInicial('polizas').fecha).toBe('expedicion');
  });

  it('CA-3 · desde posterior al hasta es un error; un solo extremo o el mismo día no', () => {
    expect(errorRango({ ...NOV, desde: '2026-12-01' })).toBe(MENSAJE_RANGO);
    expect(errorRango(NOV)).toBeNull();
    expect(errorRango({ ...NOV, hasta: '2026-11-01' })).toBeNull();
    expect(errorRango({ ...NOV, hasta: '' })).toBeNull();
    expect(rangoActivo(SIN_RANGO)).toBe(false);
    expect(rangoActivo({ ...SIN_RANGO, hasta: '2026-11-30' })).toBe(true);
  });

  it('D1 · el rango viaja dentro de los filtros y sin extremos no se envía', () => {
    expect(filtrosConRango({ q: 'x' }, NOV)).toEqual({ q: 'x', desde: '2026-11-01', hasta: '2026-11-30', fecha: 'expedicion' });
    expect(filtrosConRango({ q: 'x' }, { ...SIN_RANGO, fecha: 'inicio' })).toEqual({ q: 'x' });
    expect(filtrosLimpios(filtrosConRango({}, { ...NOV, hasta: '' }))).toEqual({ desde: '2026-11-01', fecha: 'expedicion' });
  });
});
