/** HU-020 — `puede` y `usePuede`: la interfaz muestra sólo lo que el perfil puede hacer. */

import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { Accion, UsuarioSesion } from '../../api/sesion';
import { SesionCtx, type Sesion } from '../../context/useSesion';
import { puede, usePuede } from './permisos';

describe('puede', () => {
  it('es verdadero sólo si la acción está en la lista', () => {
    expect(puede(['polizas.ver', 'polizas.crear'], 'polizas.crear')).toBe(true);
    expect(puede(['polizas.ver'], 'polizas.crear')).toBe(false);
  });

  it('sin lista de acciones falla cerrada', () => {
    expect(puede(undefined, 'dashboard.ver')).toBe(false);
    expect(puede([], 'dashboard.ver')).toBe(false);
  });
});

function Boton({ accion }: { accion: Accion }) {
  const permitido = usePuede();
  return permitido(accion) ? <button type="button">Acción</button> : null;
}

function montar(acciones: Accion[] | null, accion: Accion) {
  const usuario: UsuarioSesion | null =
    acciones === null
      ? null
      : {
          nombre: 'Julián Castro',
          correo: 'julian.castro@amerseguros.com',
          rol: 'Cobros',
          sede: 'Duitama',
          estado: 'Activo',
          iniciales: 'JC',
          agencia: 'AMER Seguros',
          permisos: ['dashboard', 'clientes', 'polizas'],
          acciones,
        };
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
      <Boton accion={accion} />
    </SesionCtx.Provider>,
  );
}

describe('usePuede', () => {
  it('HU-020 CA-3 · Cobros no ve la acción de crear póliza', () => {
    montar(['polizas.ver', 'cobros.registrar'], 'polizas.crear');

    expect(screen.queryByRole('button')).not.toBeInTheDocument();
  });

  it('muestra la acción que el perfil sí tiene', () => {
    montar(['polizas.ver', 'cobros.registrar'], 'cobros.registrar');

    expect(screen.getByRole('button', { name: 'Acción' })).toBeInTheDocument();
  });

  it('sin sesión no muestra nada', () => {
    montar(null, 'dashboard.ver');

    expect(screen.queryByRole('button')).not.toBeInTheDocument();
  });
});
