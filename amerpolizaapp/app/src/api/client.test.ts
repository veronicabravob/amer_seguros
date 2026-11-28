/** Tarea 5.2 — el cliente de API centraliza la cookie, el CSRF y el manejo de errores. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { alPerderLaSesion, ApiError, armarQuery, esCancelacion, pedir } from './client';

function respuesta(estado: number, cuerpo: unknown) {
  return {
    ok: estado >= 200 && estado < 300,
    status: estado,
    json: async () => cuerpo,
  } as Response;
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn());
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('pedir', () => {
  it('antepone /api a la ruta', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(200, { ok: true }));

    await pedir('/auth/me');

    expect(fetch).toHaveBeenCalledWith('/api/auth/me', expect.anything());
  });

  it('envía siempre las credenciales para que viaje la cookie de sesión', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(200, {}));

    await pedir('/auth/me');

    expect(vi.mocked(fetch).mock.calls[0][1]).toMatchObject({ credentials: 'include' });
  });

  it('serializa el cuerpo como JSON', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(200, {}));

    await pedir('/auth/login', { metodo: 'POST', cuerpo: { correo: 'a@b.co' } });

    const opciones = vi.mocked(fetch).mock.calls[0][1]!;
    expect(opciones.method).toBe('POST');
    expect(opciones.body).toBe('{"correo":"a@b.co"}');
    expect(opciones.headers).toMatchObject({ 'Content-Type': 'application/json' });
  });

  it('HU-028 · envía un FormData tal cual, sin Content-Type JSON y con el encabezado anti-CSRF', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(201, {}));
    const formulario = new FormData();
    formulario.append('archivo', new Blob(['%PDF-']), 'a.pdf');

    await pedir('/polizas/7/archivos', { metodo: 'POST', cuerpo: formulario });

    const opciones = vi.mocked(fetch).mock.calls[0][1]!;
    expect(opciones.body).toBe(formulario);
    expect(opciones.headers).not.toHaveProperty('Content-Type');
    expect(opciones.headers).toMatchObject({ 'X-AMER-Solicitud': '1' });
  });

  it('devuelve el cuerpo ya convertido', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(200, { nombre: 'Laura Gómez' }));

    await expect(pedir<{ nombre: string }>('/auth/me')).resolves.toEqual({
      nombre: 'Laura Gómez',
    });
  });

  it('lanza ApiError con el código y el mensaje del backend', async () => {
    vi.mocked(fetch).mockResolvedValue(
      respuesta(403, { codigo: 'cuenta_inactiva', mensaje: 'Tu cuenta está inactiva' }),
    );

    await expect(pedir('/auth/login')).rejects.toMatchObject({
      estado: 403,
      codigo: 'cuenta_inactiva',
      message: 'Tu cuenta está inactiva',
    });
  });

  it('sobrevive a una respuesta que no es JSON', async () => {
    vi.mocked(fetch).mockResolvedValue({
      ok: false,
      status: 502,
      json: async () => {
        throw new Error('no es JSON');
      },
    } as unknown as Response);

    await expect(pedir('/auth/me')).rejects.toBeInstanceOf(ApiError);
  });
});

describe('encabezados', () => {
  it.each(['GET', 'POST', 'PUT', 'PATCH', 'DELETE'] as const)(
    'envía el encabezado anti-CSRF y el Content-Type JSON en %s',
    async (metodo) => {
      vi.mocked(fetch).mockResolvedValue(respuesta(200, {}));

      await pedir('/polizas', { metodo });

      expect(vi.mocked(fetch).mock.calls[0][1]!.headers).toMatchObject({
        'X-AMER-Solicitud': '1',
        'Content-Type': 'application/json',
      });
    },
  );

  it('añade los encabezados extra sin poder quitar el de CSRF', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(200, {}));

    await pedir('/polizas', {
      metodo: 'POST',
      headers: { 'Accept-Language': 'es-CO', 'X-AMER-Solicitud': '0' },
    });

    expect(vi.mocked(fetch).mock.calls[0][1]!.headers).toMatchObject({
      'Accept-Language': 'es-CO',
      'X-AMER-Solicitud': '1',
    });
  });
});

describe('query', () => {
  it('convierte la query en querystring y omite undefined y null', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(200, []));

    await pedir('/polizas', {
      query: { estado: 'vigente', pagina: 2, sede: undefined, ramo: null, activo: false },
    });

    expect(vi.mocked(fetch).mock.calls[0][0]).toBe(
      '/api/polizas?estado=vigente&pagina=2&activo=false',
    );
  });

  it('repite la clave para los arreglos y codifica los valores', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(200, []));

    await pedir('/polizas', { query: { ramo: ['Autos', 'Hogar y vida'] } });

    expect(vi.mocked(fetch).mock.calls[0][0]).toBe('/api/polizas?ramo=Autos&ramo=Hogar+y+vida');
  });

  it('sin parámetros con valor no deja un "?" suelto', () => {
    expect(armarQuery({ a: undefined, b: null })).toBe('');
    expect(armarQuery(undefined)).toBe('');
  });
});

describe('cancelación y red', () => {
  it('pasa la señal a fetch', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(200, {}));
    const control = new AbortController();

    await pedir('/polizas', { signal: control.signal });

    expect(vi.mocked(fetch).mock.calls[0][1]!.signal).toBe(control.signal);
  });

  it('un fallo de red se convierte en ApiError 0 sin_conexion', async () => {
    vi.mocked(fetch).mockRejectedValue(new TypeError('Failed to fetch'));

    const fallo = await pedir('/polizas').catch((e: unknown) => e);

    expect(fallo).toBeInstanceOf(ApiError);
    expect(fallo).toMatchObject({ estado: 0, codigo: 'sin_conexion', sinConexion: true });
    expect((fallo as ApiError).transitorio).toBe(true);
  });

  it('una cancelación no se disfraza de error de red', async () => {
    vi.mocked(fetch).mockRejectedValue(new DOMException('cancelada', 'AbortError'));

    const fallo = await pedir('/polizas').catch((e: unknown) => e);

    expect(fallo).not.toBeInstanceOf(ApiError);
    expect(esCancelacion(fallo)).toBe(true);
  });
});

describe('errores tipados', () => {
  it('403 sin_permiso se reconoce como prohibido', async () => {
    vi.mocked(fetch).mockResolvedValue(
      respuesta(403, { codigo: 'sin_permiso', mensaje: 'No tienes permiso', campo: null }),
    );

    await expect(pedir('/configuracion/usuarios')).rejects.toMatchObject({
      estado: 403,
      codigo: 'sin_permiso',
      prohibido: true,
      sinSesion: false,
    });
  });

  it('403 de CSRF conserva su código', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(403, { codigo: 'csrf', mensaje: 'x' }));

    await expect(pedir('/polizas', { metodo: 'POST' })).rejects.toMatchObject({
      codigo: 'csrf',
    });
  });

  it('un 403 sin código se trata como sin_permiso', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(403, { mensaje: 'Prohibido' }));

    await expect(pedir('/polizas')).rejects.toMatchObject({ codigo: 'sin_permiso' });
  });

  it('un 403 no avisa de pérdida de sesión', async () => {
    const escucha = vi.fn();
    const dejar = alPerderLaSesion(escucha);
    vi.mocked(fetch).mockResolvedValue(respuesta(403, { codigo: 'sin_permiso' }));

    await expect(pedir('/polizas')).rejects.toBeInstanceOf(ApiError);

    expect(escucha).not.toHaveBeenCalled();
    dejar();
  });

  it('422 entrada_invalida expone el detalle y el campo', async () => {
    const detalle = [{ type: 'missing', loc: ['body', 'correo'], msg: 'Field required' }];
    vi.mocked(fetch).mockResolvedValue(
      respuesta(422, { codigo: 'entrada_invalida', mensaje: 'Revisa', campo: 'correo', detalle }),
    );

    await expect(pedir('/clientes', { metodo: 'POST', cuerpo: {} })).rejects.toMatchObject({
      estado: 422,
      codigo: 'entrada_invalida',
      campo: 'correo',
      detalle,
    });
  });

  it.each([
    [404, 'no_encontrado'],
    [409, 'conflicto'],
  ])('%i conserva el código %s', async (estado, codigo) => {
    vi.mocked(fetch).mockResolvedValue(respuesta(estado, { codigo, mensaje: 'x', campo: null }));

    await expect(pedir('/polizas/1')).rejects.toMatchObject({ estado, codigo, detalle: null });
  });

  it('un 5xx es transitorio', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(503, { codigo: 'x', mensaje: 'caído' }));

    await expect(pedir('/polizas')).rejects.toMatchObject({ transitorio: true });
  });
});

describe('manejo del 401', () => {
  it('avisa a quien escuche cuando el API responde 401', async () => {
    const escucha = vi.fn();
    const dejar = alPerderLaSesion(escucha);
    vi.mocked(fetch).mockResolvedValue(respuesta(401, { codigo: 'sin_sesion' }));

    await expect(pedir('/polizas')).rejects.toBeInstanceOf(ApiError);

    expect(escucha).toHaveBeenCalledOnce();
    dejar();
  });

  it('no avisa cuando la llamada pidió silenciar el 401', async () => {
    const escucha = vi.fn();
    const dejar = alPerderLaSesion(escucha);
    vi.mocked(fetch).mockResolvedValue(respuesta(401, { codigo: 'credenciales_invalidas' }));

    await expect(
      pedir('/auth/login', { metodo: 'POST', silenciarSinSesion: true }),
    ).rejects.toBeInstanceOf(ApiError);

    expect(escucha).not.toHaveBeenCalled();
    dejar();
  });

  it('deja de avisar después de darse de baja', async () => {
    const escucha = vi.fn();
    alPerderLaSesion(escucha)();
    vi.mocked(fetch).mockResolvedValue(respuesta(401, {}));

    await expect(pedir('/polizas')).rejects.toBeInstanceOf(ApiError);

    expect(escucha).not.toHaveBeenCalled();
  });
});
