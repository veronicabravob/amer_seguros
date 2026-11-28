/** HU-002 — la barra lateral: menú por permisos, sección activa e identidad del usuario. */

import { render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import type { UsuarioSesion } from '../../api/sesion';
import { SesionCtx, type Sesion } from '../../context/useSesion';
import Sidebar from './Sidebar';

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

const carlos: UsuarioSesion = {
  ...laura,
  nombre: 'Carlos Rincón',
  correo: 'carlos.rincon@amerseguros.com',
  rol: 'Asesor comercial',
  iniciales: 'CR',
  permisos: ['dashboard', 'clientes', 'polizas'],
};

function montar(usuario: UsuarioSesion, ruta = '/dashboard') {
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
      <MemoryRouter initialEntries={[ruta]}>
        <Sidebar />
      </MemoryRouter>
    </SesionCtx.Provider>,
  );
}

function activos() {
  return screen.getAllByRole('link').filter((a) => a.classList.contains('active'));
}

describe('Sidebar · sección activa (CA-1)', () => {
  it('una ruta hija de /polizas resalta "Pólizas" y sólo ése', () => {
    montar(laura, '/polizas/PZ001');

    expect(activos().map((a) => a.textContent)).toEqual(['Pólizas']);
    expect(screen.getByTestId('menu-polizas')).toHaveAttribute('aria-current', 'page');
  });

  it('una ruta hija de configuración resalta "Configuración"', () => {
    montar(laura, '/configuracion/usuarios/nuevo');

    expect(activos().map((a) => a.textContent)).toEqual(['Configuración']);
  });

  it('en /dashboard el activo es "Inicio"', () => {
    montar(laura, '/dashboard');

    expect(activos().map((a) => a.textContent)).toEqual(['Inicio']);
  });
});

describe('Sidebar · menú según permisos (CA-5)', () => {
  it('el Administrador ve los cuatro ítems con sus grupos', () => {
    montar(laura);
    const menu = screen.getByRole('navigation', { name: 'Menú principal' });

    expect(within(menu).getAllByRole('link').map((a) => a.textContent)).toEqual([
      'Inicio',
      'Clientes',
      'Pólizas',
      'Configuración',
    ]);
    expect(within(menu).getByText('Sistema')).toBeInTheDocument();
  });

  it('un rol sin configuración no ve el ítem ni el grupo Sistema', () => {
    montar(carlos);

    expect(screen.queryByTestId('menu-configuracion')).not.toBeInTheDocument();
    expect(screen.queryByText('Sistema')).not.toBeInTheDocument();
    expect(screen.getByTestId('menu-polizas')).toBeInTheDocument();
  });
});

describe('Sidebar · identidad (CA-4)', () => {
  it('el pie muestra nombre, rol e iniciales del usuario', () => {
    montar(carlos);
    const pie = screen.getByTestId('side-usuario');

    expect(pie).toHaveTextContent('Carlos Rincón');
    expect(pie).toHaveTextContent('Asesor comercial');
    expect(pie).toHaveTextContent('CR');
  });
});
