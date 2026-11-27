/** Tareas 5.4 y 5.5 — ninguna pantalla es alcanzable sin sesión (CA-4). */

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Link, MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { SesionProvider } from '../../context/SesionContext';
import { useSesion } from '../../context/useSesion';
import RutaProtegida from './RutaProtegida';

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

function LoginFalso() {
  const ubicacion = useLocation();
  const estado = ubicacion.state as { desde?: { pathname: string } } | null;
  return (
    <div>
      <span>pantalla de ingreso</span>
      <span data-testid="desde">{estado?.desde?.pathname ?? 'sin-origen'}</span>
    </div>
  );
}

function montar(rutaInicial = '/polizas') {
  return render(
    <MemoryRouter initialEntries={[rutaInicial]}>
      <SesionProvider>
        <Routes>
          <Route path="/login" element={<LoginFalso />} />
          <Route element={<RutaProtegida />}>
            <Route path="/polizas" element={<div>listado de pólizas</div>} />
            <Route path="/dashboard" element={<div>tablero</div>} />
          </Route>
        </Routes>
      </SesionProvider>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn());
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('sin sesión', () => {
  it('redirige a /login', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(401, { codigo: 'sin_sesion' }));

    montar('/polizas');

    expect(await screen.findByText('pantalla de ingreso')).toBeInTheDocument();
    expect(screen.queryByText('listado de pólizas')).not.toBeInTheDocument();
  });

  it('recuerda la ruta que se había pedido', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(401, {}));

    montar('/polizas');

    await waitFor(() => expect(screen.getByTestId('desde')).toHaveTextContent('/polizas'));
  });
});

describe('mientras se averigua si hay sesión', () => {
  it('no pinta la pantalla protegida', () => {
    vi.mocked(fetch).mockReturnValue(new Promise(() => {}));

    montar('/polizas');

    expect(screen.queryByText('listado de pólizas')).not.toBeInTheDocument();
  });

  it('no parpadea hacia /login', () => {
    vi.mocked(fetch).mockReturnValue(new Promise(() => {}));

    montar('/polizas');

    expect(screen.queryByText('pantalla de ingreso')).not.toBeInTheDocument();
  });
});

describe('con sesión', () => {
  it('deja ver la pantalla protegida', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(200, laura));

    montar('/polizas');

    expect(await screen.findByText('listado de pólizas')).toBeInTheDocument();
  });

  it('el tablero también queda detrás de la puerta', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(200, laura));

    montar('/dashboard');

    expect(await screen.findByText('tablero')).toBeInTheDocument();
  });
});

describe('estado de carga y errores al arrancar', () => {
  it('muestra un estado de carga en vez de la pantalla en blanco', () => {
    vi.mocked(fetch).mockReturnValue(new Promise(() => {}));

    montar('/polizas');

    expect(screen.getByRole('status')).toHaveTextContent('Cargando');
  });

  it('un fallo de red no manda a /login: ofrece reintentar', async () => {
    vi.mocked(fetch).mockRejectedValue(new TypeError('Failed to fetch'));

    montar('/polizas');

    expect(await screen.findByTestId('sesion-error')).toHaveTextContent(
      'No se pudo conectar con el servidor',
    );
    expect(screen.queryByText('pantalla de ingreso')).not.toBeInTheDocument();
  });

  it('un 5xx tampoco manda a /login', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(502, {}));

    montar('/polizas');

    expect(await screen.findByTestId('btn-reintentar-sesion')).toBeInTheDocument();
    expect(screen.queryByText('pantalla de ingreso')).not.toBeInTheDocument();
  });

  it('reintentar con el servidor de vuelta muestra la pantalla pedida', async () => {
    vi.mocked(fetch)
      .mockRejectedValueOnce(new TypeError('Failed to fetch'))
      .mockResolvedValueOnce(respuesta(200, laura));
    montar('/polizas');

    await userEvent.click(await screen.findByTestId('btn-reintentar-sesion'));

    expect(await screen.findByText('listado de pólizas')).toBeInTheDocument();
  });
});

describe('revalidación al cambiar de ruta (CA-3, RN-3)', () => {
  function SalirFalso() {
    const { cerrarSesion } = useSesion();
    return <button onClick={() => cerrarSesion()}>Cerrar sesión</button>;
  }

  function Menu() {
    return (
      <nav>
        <Link to="/polizas">Pólizas</Link>
        <Link to="/dashboard">Inicio</Link>
        <SalirFalso />
      </nav>
    );
  }

  function montarConMenu(rutaInicial = '/dashboard') {
    return render(
      <MemoryRouter initialEntries={[rutaInicial]}>
        <SesionProvider>
          <Routes>
            <Route path="/login" element={<LoginFalso />} />
            <Route element={<RutaProtegida />}>
              <Route
                path="/polizas"
                element={
                  <>
                    <Menu />
                    <div>listado de pólizas</div>
                  </>
                }
              />
              <Route
                path="/dashboard"
                element={
                  <>
                    <Menu />
                    <div>tablero</div>
                  </>
                }
              />
            </Route>
          </Routes>
        </SesionProvider>
      </MemoryRouter>,
    );
  }

  function llamadasAMe() {
    return vi.mocked(fetch).mock.calls.filter(([url]) => url === '/api/auth/me').length;
  }

  let ahora = 5_000_000;
  beforeEach(() => {
    ahora = 5_000_000;
    vi.spyOn(Date, 'now').mockImplementation(() => ahora);
  });

  it('no repite la consulta al montar con la sesión recién confirmada', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(200, laura));

    montarConMenu();
    await screen.findByText('tablero');

    expect(llamadasAMe()).toBe(1);
  });

  it('si la sesión murió, navegar por el menú lleva a /login recordando la ruta', async () => {
    vi.mocked(fetch).mockResolvedValueOnce(respuesta(200, laura));
    montarConMenu();
    await screen.findByText('tablero');
    vi.mocked(fetch).mockResolvedValue(respuesta(401, { codigo: 'sin_sesion' }));

    await userEvent.click(screen.getByRole('link', { name: 'Pólizas' }));

    expect(await screen.findByText('pantalla de ingreso')).toBeInTheDocument();
    expect(screen.getByTestId('desde')).toHaveTextContent('/polizas');
  });

  it('no consulta más de una vez cada 30 s al navegar', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(200, laura));
    montarConMenu();
    await screen.findByText('tablero');

    await userEvent.click(screen.getByRole('link', { name: 'Pólizas' }));
    await waitFor(() => expect(llamadasAMe()).toBe(2));
    ahora += 5_000;
    await userEvent.click(screen.getByRole('link', { name: 'Inicio' }));
    await userEvent.click(screen.getByRole('link', { name: 'Pólizas' }));
    expect(llamadasAMe()).toBe(2);

    ahora += 30_000;
    await userEvent.click(screen.getByRole('link', { name: 'Inicio' }));
    await waitFor(() => expect(llamadasAMe()).toBe(3));
  });

  it('un fallo de red al revalidar deja seguir navegando', async () => {
    vi.mocked(fetch).mockResolvedValueOnce(respuesta(200, laura));
    montarConMenu();
    await screen.findByText('tablero');
    vi.mocked(fetch).mockRejectedValue(new TypeError('Failed to fetch'));

    await userEvent.click(screen.getByRole('link', { name: 'Pólizas' }));

    expect(await screen.findByText('listado de pólizas')).toBeInTheDocument();
    await waitFor(() => expect(llamadasAMe()).toBe(2));
    expect(screen.queryByText('pantalla de ingreso')).not.toBeInTheDocument();
  });

  it('al cerrar sesión a propósito no se guarda la ruta de origen', async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(respuesta(200, laura))
      .mockResolvedValueOnce(respuesta(200, { mensaje: 'Sesión cerrada' }));
    montarConMenu('/polizas');
    await screen.findByText('listado de pólizas');

    await userEvent.click(screen.getByText('Cerrar sesión'));

    expect(await screen.findByText('pantalla de ingreso')).toBeInTheDocument();
    expect(screen.getByTestId('desde')).toHaveTextContent('sin-origen');
  });
});
