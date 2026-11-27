/** La barra superior muestra la agencia (HU-002) y la sede de quien inició sesión. */

import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import type { UsuarioSesion } from '../../api/sesion';
import { SearchProvider } from '../../context/SearchContext';
import { SesionCtx, type Sesion } from '../../context/useSesion';
import Topbar from './Topbar';

const laura: UsuarioSesion = {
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

function Ruta() {
  return <div data-testid="ruta">{useLocation().pathname}</div>;
}

function montar(usuario: UsuarioSesion | null, ruta = '/clientes') {
  const sesion: Sesion = {
    usuario,
    cargando: false,
    errorCarga: null,
    salidaExplicita: false,
    ingresar: vi.fn(),
    cerrarSesion: vi.fn(),
    reintentar: vi.fn(),
    revalidar: vi.fn(),
  };
  return render(
    <SesionCtx.Provider value={sesion}>
      <SearchProvider>
        <MemoryRouter initialEntries={[ruta]}>
          <Topbar />
          <Routes>
            <Route path="*" element={<Ruta />} />
          </Routes>
        </MemoryRouter>
      </SearchProvider>
    </SesionCtx.Provider>,
  );
}

describe('Topbar', () => {
  it('HU-002 CA-4 · muestra el nombre de la agencia de la sesión', () => {
    montar(laura);

    expect(screen.getByTestId('topbar-agencia')).toHaveTextContent('AMER Seguros');
  });

  it('muestra la sede del usuario junto a la agencia', () => {
    montar(laura);

    expect(screen.getByTestId('topbar-sede')).toHaveTextContent('Duitama');
  });

  it('sin sede conocida sólo se ve la agencia', () => {
    montar({ ...laura, sede: '  ' });

    expect(screen.getByTestId('topbar-agencia')).toHaveTextContent('AMER Seguros');
    expect(screen.queryByTestId('topbar-sede')).not.toBeInTheDocument();
  });

  it('sin agencia en la sesión usa el nombre por defecto', () => {
    montar({ ...laura, agencia: '' });

    expect(screen.getByTestId('topbar-agencia')).toHaveTextContent('AMER Seguros');
  });

  it('HU-003 · el campo de búsqueda tiene etiqueta y Enter lleva al listado de pólizas', async () => {
    const usuario = userEvent.setup();
    montar(laura, '/clientes');
    const campo = screen.getByRole('textbox', { name: 'Buscar póliza, cliente o documento' });

    await usuario.type(campo, 'andina');
    expect(screen.getByTestId('ruta')).toHaveTextContent('/clientes');
    await usuario.keyboard('{Enter}');

    expect(screen.getByTestId('ruta')).toHaveTextContent('/polizas');
    expect(screen.getByTestId('busqueda-global')).toHaveValue('andina');
  });

  it('HU-003 · en el listado de pólizas Enter no navega', async () => {
    const usuario = userEvent.setup();
    montar(laura, '/polizas');
    await usuario.type(screen.getByTestId('busqueda-global'), 'x{Enter}');
    expect(screen.getByTestId('ruta')).toHaveTextContent('/polizas');
  });
});
