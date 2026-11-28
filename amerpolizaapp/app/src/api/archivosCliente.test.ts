/** HU-031 — llamadas de los archivos del cliente. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { eliminarArchivoCliente, subirArchivoCliente, urlDescargaCliente } from './archivosCliente';

const respuesta = (estado: number, cuerpo: unknown = {}) =>
  ({ ok: estado < 300, status: estado, headers: new Headers(), json: async () => cuerpo }) as Response;

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(respuesta(201, { id: 1 })));
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('archivos del cliente', () => {
  it('CA-1 y CA-6 · sube multipart con el tipo de documento elegido', async () => {
    const elegido = new File(['%PDF-'], 'rut.pdf');
    await subirArchivoCliente(4, elegido, 'rut');

    const [url, opciones] = vi.mocked(fetch).mock.calls[0];
    expect(String(url)).toMatch(/\/clientes\/4\/archivos$/);
    expect(opciones?.method).toBe('POST');
    const cuerpo = opciones?.body as FormData;
    expect(cuerpo.get('archivo')).toBeInstanceOf(File);
    expect(cuerpo.get('tipo_documento')).toBe('rut');
    // El navegador pone el Content-Type multipart con su límite.
    const encabezados = (opciones?.headers ?? {}) as Record<string, string>;
    expect(encabezados['Content-Type']).toBeUndefined();
  });

  it('CA-6 · sin tipo no manda el campo', async () => {
    await subirArchivoCliente(4, new File(['%PDF-'], 'a.pdf'));
    const cuerpo = vi.mocked(fetch).mock.calls[0][1]?.body as FormData;
    expect(cuerpo.has('tipo_documento')).toBe(false);
  });

  it('CA-4 y CA-5 · rutas de descarga y eliminación cuelgan del cliente', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(204));
    await eliminarArchivoCliente(4, 9);
    const [url, opciones] = vi.mocked(fetch).mock.calls[0];
    expect(String(url)).toMatch(/\/clientes\/4\/archivos\/9$/);
    expect(opciones?.method).toBe('DELETE');
    expect(urlDescargaCliente(4, 9)).toMatch(/\/clientes\/4\/archivos\/9\/descarga$/);
  });
});
