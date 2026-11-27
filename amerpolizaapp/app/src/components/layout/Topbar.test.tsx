/** La barra superior muestra la agencia (HU-002) y la sede de quien inició sesión. */

import { render, screen } from '@testing-library/react';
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

function montar(usuario: UsuarioSesion | null) {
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
        <Topbar />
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
});
