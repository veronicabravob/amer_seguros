/** HU-002 CA-5 — la ruta directa a una sección sin permiso responde "No tienes permiso". */

import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import type { Seccion, UsuarioSesion } from '../../api/sesion';
import { SesionCtx, type Sesion } from '../../context/useSesion';
import RutaConPermiso from './RutaConPermiso';

function usuarioCon(permisos: Seccion[]): UsuarioSesion {
  return {
    nombre: 'Carlos Rincón',
    correo: 'carlos.rincon@amerseguros.com',
    rol: 'Asesor comercial',
    sede: 'Tunja',
    estado: 'Activo',
    iniciales: 'CR',
    agencia: 'AMER Seguros',
    permisos,
  };
}

function Ruta() {
  return <span data-testid="ruta-actual">{useLocation().pathname}</span>;
}

function montar(usuario: UsuarioSesion | null, ruta = '/configuracion/usuarios') {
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
        <Ruta />
        <Routes>
          <Route path="/dashboard" element={<div>tablero</div>} />
          <Route path="/configuracion" element={<RutaConPermiso seccion="configuracion" />}>
            <Route path="usuarios" element={<div>usuarios del sistema</div>} />
          </Route>
        </Routes>
      </MemoryRouter>
    </SesionCtx.Provider>,
  );
}

describe('RutaConPermiso', () => {
  it('con permiso deja ver la pantalla', () => {
    montar(usuarioCon(['dashboard', 'configuracion']));

    expect(screen.getByText('usuarios del sistema')).toBeInTheDocument();
    expect(screen.queryByTestId('sin-permiso')).not.toBeInTheDocument();
  });

  it('sin permiso muestra "No tienes permiso" y oculta la pantalla', () => {
    montar(usuarioCon(['dashboard', 'clientes', 'polizas']));

    expect(screen.getByTestId('sin-permiso')).toHaveTextContent('No tienes permiso');
    expect(screen.queryByText('usuarios del sistema')).not.toBeInTheDocument();
  });

  it('sin permiso no cambia la ruta del navegador', () => {
    montar(usuarioCon(['dashboard']));

    expect(screen.getByTestId('ruta-actual')).toHaveTextContent('/configuracion/usuarios');
  });

  it('sin usuario tampoco deja pasar', () => {
    montar(null);

    expect(screen.getByTestId('sin-permiso')).toBeInTheDocument();
  });

  it('ofrece volver a Inicio', async () => {
    montar(usuarioCon(['dashboard']));

    await userEvent.click(screen.getByTestId('sin-permiso-inicio'));

    expect(screen.getByText('tablero')).toBeInTheDocument();
  });
});
