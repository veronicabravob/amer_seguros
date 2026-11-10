/** La barra superior muestra la sede de quien inició sesión. */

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
  it('muestra la sede del usuario de la sesión', () => {
    montar(laura);

    expect(screen.getByTestId('topbar-sede')).toHaveTextContent('Duitama');
  });

  it('sin sede conocida muestra el nombre de la agencia', () => {
    montar({ ...laura, sede: '' });

    expect(screen.getByTestId('topbar-sede')).toHaveTextContent('AMER SEGUROS');
  });
});
