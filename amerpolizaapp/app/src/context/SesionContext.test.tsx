/** Tarea 5.3 — el contexto de sesión pregunta al backend y trata el 401. */

import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { SesionProvider } from './SesionContext';
import { useSesion } from './useSesion';

const laura = {
  nombre: 'Laura Gómez',
  correo: 'laura.gomez@amerseguros.com',
  rol: 'Administrador',
  sede: 'Duitama',
  estado: 'Activo',
  iniciales: 'LG',
  agencia: 'AMER Seguros',
  permisos: ['dashboard', 'clientes', 'polizas', 'configuracion'],
  acciones: ['dashboard.ver', 'configuracion.ver'],
};

function respuesta(estado: number, cuerpo: unknown) {
  return {
    ok: estado >= 200 && estado < 300,
    status: estado,
    json: async () => cuerpo,
  } as Response;
}

function Sonda() {
  const {
    usuario,
    cargando,
    errorCarga,
    salidaExplicita,
    ingresar,
    cerrarSesion,
    reintentar,
    revalidar,
  } = useSesion();
  return (
    <div>
      <span data-testid="estado">
        {cargando
          ? 'cargando'
          : errorCarga !== null
            ? `error:${errorCarga.codigo}`
            : (usuario?.nombre ?? 'sin-sesion')}
      </span>
      <span data-testid="salida">{salidaExplicita ? 'explicita' : 'no'}</span>
      <button onClick={() => ingresar('laura.gomez@amerseguros.com', 'Amer2026*demo')}>
        entrar
      </button>
      <button onClick={() => cerrarSesion()}>salir</button>
      <button onClick={() => reintentar()}>reintentar</button>
      <button onClick={() => revalidar()}>revalidar</button>
      <button onClick={() => revalidar({ forzar: true })}>forzar</button>
    </div>
  );
}

function montar() {
  return render(
    <SesionProvider>
      <Sonda />
    </SesionProvider>,
  );
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn());
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('arranque', () => {
  it('empieza en cargando antes de saber si hay sesión', () => {
    vi.mocked(fetch).mockReturnValue(new Promise(() => {}));

    montar();

    expect(screen.getByTestId('estado')).toHaveTextContent('cargando');
  });

  it('consulta GET /api/auth/me al montar', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(200, laura));

    montar();

    await waitFor(() => expect(fetch).toHaveBeenCalledWith('/api/auth/me', expect.anything()));
  });

  it('deja el usuario cuando hay sesión', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(200, laura));

    montar();

    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('Laura Gómez'));
  });

  it('un 401 al arrancar deja el usuario en nulo', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(401, { codigo: 'sin_sesion' }));

    montar();

    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('sin-sesion'));
  });

  it('un fallo de red no se confunde con "sin sesión": queda como error de carga', async () => {
    vi.mocked(fetch).mockRejectedValue(new TypeError('Failed to fetch'));

    montar();

    await waitFor(() =>
      expect(screen.getByTestId('estado')).toHaveTextContent('error:sin_conexion'),
    );
  });

  it('un 5xx tampoco se confunde con "sin sesión"', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(503, { codigo: 'caido', mensaje: 'x' }));

    montar();

    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('error:caido'));
  });

  it('reintentar repite la consulta y recupera la sesión', async () => {
    vi.mocked(fetch)
      .mockRejectedValueOnce(new TypeError('Failed to fetch'))
      .mockResolvedValueOnce(respuesta(200, laura));
    montar();
    await waitFor(() =>
      expect(screen.getByTestId('estado')).toHaveTextContent('error:sin_conexion'),
    );

    await userEvent.click(screen.getByText('reintentar'));

    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('Laura Gómez'));
  });
});

describe('revalidación de la sesión', () => {
  let ahora = 1_000_000;

  beforeEach(() => {
    ahora = 1_000_000;
    vi.spyOn(Date, 'now').mockImplementation(() => ahora);
  });

  async function montarConSesion() {
    vi.mocked(fetch).mockResolvedValueOnce(respuesta(200, laura));
    montar();
    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('Laura Gómez'));
    vi.mocked(fetch).mockClear();
  }

  function llamadasAMe() {
    return vi.mocked(fetch).mock.calls.filter(([url]) => url === '/api/auth/me').length;
  }

  it('un 401 al revalidar vacía la sesión (cuenta desactivada o caducada)', async () => {
    await montarConSesion();
    vi.mocked(fetch).mockResolvedValue(respuesta(401, { codigo: 'sin_sesion' }));

    await userEvent.click(screen.getByText('revalidar'));

    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('sin-sesion'));
    expect(screen.getByTestId('salida')).toHaveTextContent('no');
  });

  it('un fallo de red al revalidar no cierra la sesión', async () => {
    await montarConSesion();
    vi.mocked(fetch).mockRejectedValue(new TypeError('Failed to fetch'));

    await userEvent.click(screen.getByText('revalidar'));

    await waitFor(() => expect(llamadasAMe()).toBe(1));
    expect(screen.getByTestId('estado')).toHaveTextContent('Laura Gómez');
  });

  it('no consulta más de una vez cada 30 s', async () => {
    await montarConSesion();
    vi.mocked(fetch).mockResolvedValue(respuesta(200, laura));

    await userEvent.click(screen.getByText('revalidar'));
    await waitFor(() => expect(llamadasAMe()).toBe(1));
    ahora += 10_000;
    await userEvent.click(screen.getByText('revalidar'));
    ahora += 19_000;
    await userEvent.click(screen.getByText('revalidar'));
    expect(llamadasAMe()).toBe(1);

    ahora += 1_000;
    await userEvent.click(screen.getByText('revalidar'));
    await waitFor(() => expect(llamadasAMe()).toBe(2));
  });

  it('forzar salta el mínimo', async () => {
    await montarConSesion();
    vi.mocked(fetch).mockResolvedValue(respuesta(200, laura));

    await userEvent.click(screen.getByText('revalidar'));
    await waitFor(() => expect(llamadasAMe()).toBe(1));
    await userEvent.click(screen.getByText('forzar'));

    await waitFor(() => expect(llamadasAMe()).toBe(2));
  });

  it('volver a la pestaña revalida', async () => {
    await montarConSesion();
    vi.mocked(fetch).mockResolvedValue(respuesta(401, { codigo: 'sin_sesion' }));

    act(() => {
      document.dispatchEvent(new Event('visibilitychange'));
    });

    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('sin-sesion'));
  });

  it('volver a la ventana (focus) revalida', async () => {
    await montarConSesion();
    vi.mocked(fetch).mockResolvedValue(respuesta(401, { codigo: 'sin_sesion' }));

    act(() => {
      window.dispatchEvent(new Event('focus'));
    });

    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('sin-sesion'));
  });

  it('restaurar la página desde la caché de ida y vuelta revalida aunque sea pronto', async () => {
    await montarConSesion();
    vi.mocked(fetch).mockResolvedValue(respuesta(200, laura));
    await userEvent.click(screen.getByText('revalidar'));
    await waitFor(() => expect(llamadasAMe()).toBe(1));
    vi.mocked(fetch).mockResolvedValue(respuesta(401, { codigo: 'sin_sesion' }));

    const evento = new Event('pageshow') as PageTransitionEvent;
    Object.defineProperty(evento, 'persisted', { value: true });
    act(() => {
      window.dispatchEvent(evento);
    });

    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('sin-sesion'));
  });

  it('un pageshow normal (sin bfcache) no consulta', async () => {
    await montarConSesion();

    act(() => {
      window.dispatchEvent(new Event('pageshow'));
    });

    expect(llamadasAMe()).toBe(0);
  });

  it('sin sesión no se escuchan foco ni visibilidad', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(401, {}));
    montar();
    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('sin-sesion'));
    vi.mocked(fetch).mockClear();

    act(() => {
      window.dispatchEvent(new Event('focus'));
    });

    expect(fetch).not.toHaveBeenCalled();
  });

  it('una revalidación en vuelo no resucita la sesión tras cerrar sesión', async () => {
    await montarConSesion();
    let responderMe: (r: Response) => void = () => {};
    vi.mocked(fetch)
      .mockReturnValueOnce(
        new Promise<Response>((r) => {
          responderMe = r;
        }),
      )
      .mockResolvedValueOnce(respuesta(200, { mensaje: 'Sesión cerrada' }));

    await userEvent.click(screen.getByText('revalidar'));
    await userEvent.click(screen.getByText('salir'));
    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('sin-sesion'));
    await act(async () => responderMe(respuesta(200, laura)));

    expect(screen.getByTestId('estado')).toHaveTextContent('sin-sesion');
  });

  it('refresca los datos del usuario si cambiaron', async () => {
    await montarConSesion();
    vi.mocked(fetch).mockResolvedValue(respuesta(200, { ...laura, nombre: 'Laura G. Gómez' }));

    await userEvent.click(screen.getByText('revalidar'));

    await waitFor(() =>
      expect(screen.getByTestId('estado')).toHaveTextContent('Laura G. Gómez'),
    );
  });
});

describe('ingresar y salir', () => {
  it('ingresar guarda el usuario que devuelve el backend', async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(respuesta(401, {}))
      .mockResolvedValueOnce(respuesta(200, { usuario: laura }));
    montar();
    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('sin-sesion'));

    await userEvent.click(screen.getByText('entrar'));

    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('Laura Gómez'));
  });

  it('cerrar sesión vacía el usuario', async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(respuesta(200, laura))
      .mockResolvedValueOnce(respuesta(200, { mensaje: 'Sesión cerrada' }));
    montar();
    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('Laura Gómez'));

    await userEvent.click(screen.getByText('salir'));

    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('sin-sesion'));
  });

  it('cerrar sesión marca la salida como explícita y volver a ingresar la limpia', async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(respuesta(200, laura))
      .mockResolvedValueOnce(respuesta(200, { mensaje: 'Sesión cerrada' }))
      .mockResolvedValueOnce(respuesta(200, { usuario: laura }));
    montar();
    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('Laura Gómez'));

    await userEvent.click(screen.getByText('salir'));
    await waitFor(() => expect(screen.getByTestId('salida')).toHaveTextContent('explicita'));

    await userEvent.click(screen.getByText('entrar'));
    await waitFor(() => expect(screen.getByTestId('salida')).toHaveTextContent('no'));
  });

  it('si el logout falla, la sesión se da por terminada igualmente', async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(respuesta(200, laura))
      .mockRejectedValueOnce(new Error('sin red'));
    montar();
    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('Laura Gómez'));

    await userEvent.click(screen.getByText('salir'));

    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('sin-sesion'));
  });
});

describe('pérdida de sesión durante el uso', () => {
  it('un 401 de cualquier llamada vacía la sesión (cuenta desactivada o caducidad)', async () => {
    vi.mocked(fetch).mockResolvedValueOnce(respuesta(200, laura));
    montar();
    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('Laura Gómez'));

    vi.mocked(fetch).mockResolvedValue(respuesta(401, { codigo: 'sin_sesion' }));
    const { pedir } = await import('../api/client');
    // El aviso de "sin sesión" cambia el estado del proveedor: va dentro de act.
    await act(async () => {
      await expect(pedir('/polizas')).rejects.toBeTruthy();
    });

    await waitFor(() => expect(screen.getByTestId('estado')).toHaveTextContent('sin-sesion'));
  });
});
