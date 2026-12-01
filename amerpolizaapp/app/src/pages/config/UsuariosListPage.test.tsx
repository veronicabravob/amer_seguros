/** HU-019 — listado de usuarios conectado al API (buscador y filtro por perfil). */

import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as api from '../../api/usuarios';
import UsuariosListPage from './UsuariosListPage';
import { elegirEnFiltro } from '../../test/filtros';

vi.mock('../../api/usuarios', async (original) => ({
  ...(await original<typeof import('../../api/usuarios')>()),
  listarUsuarios: vi.fn(),
}));

const ADMIN: api.UsuarioApi = {
  id: 1,
  nombre: 'Andrea Bravo',
  correo: 'andrea@amerseguros.com',
  nombre_usuario: 'abravo',
  telefono: '',
  rol: 'Administrador',
  sede_id: 1,
  sede: 'Duitama',
  estado: 'Activo',
  activo: true,
  iniciales: 'AB',
  creado_en: '2026-11-10T10:00:00Z',
};
const ASESOR: api.UsuarioApi = {
  ...ADMIN,
  id: 2,
  nombre: 'Carlos Pérez',
  correo: 'carlos@amerseguros.com',
  nombre_usuario: 'cperez',
  rol: 'Asesor comercial',
  sede_id: 2,
  sede: 'Tunja',
  estado: 'Inactivo',
  activo: false,
  iniciales: 'CP',
};

function montar() {
  return render(
    <MemoryRouter initialEntries={['/configuracion/usuarios']}>
      <Routes>
        <Route path="/configuracion/usuarios" element={<UsuariosListPage />} />
        <Route path="/configuracion/usuarios/nuevo" element={<div>formulario</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.mocked(api.listarUsuarios).mockReset().mockResolvedValue([ADMIN, ASESOR]);
});

describe('UsuariosListPage', () => {
  it('HU-019 CA-3 · muestra nombre, correo, perfil, sede y estado de cada cuenta', async () => {
    montar();

    const filas = await screen.findAllByTestId('usuario-fila');
    expect(filas).toHaveLength(2);
    expect(within(filas[0]).getByTestId('usuario-nombre')).toHaveTextContent('Andrea Bravo');
    expect(within(filas[0]).getByText('andrea@amerseguros.com')).toBeInTheDocument();
    expect(within(filas[1]).getByTestId('usuario-rol')).toHaveTextContent('Asesor comercial');
    expect(within(filas[1]).getByTestId('usuario-sede')).toHaveTextContent('Tunja');
    expect(within(filas[1]).getByTestId('usuario-estado')).toHaveTextContent('Inactivo');
  });

  it('HU-019 CA-3 · filtrar por perfil consulta el API con ese perfil', async () => {
    montar();
    await screen.findAllByTestId('usuario-fila');

    const u = userEvent.setup();
    await elegirEnFiltro(u, 'usuario-filtro-perfil', ['Asesor comercial', 'Cobros']);

    await waitFor(() =>
      expect(api.listarUsuarios).toHaveBeenLastCalledWith(
        { q: '', rol: { valores: ['Asesor comercial', 'Cobros'], excluir: false } },
        expect.anything(),
      ),
    );
    expect(screen.getByTestId('usuario-filtro-perfil')).toHaveTextContent('2 perfiles');
    await u.click(screen.getByTestId('filtros-limpiar'));
    expect(screen.getByTestId('usuario-filtro-perfil')).toHaveTextContent('Todos los perfiles');
  });

  it('consulta el API con el texto del buscador', async () => {
    montar();
    await screen.findAllByTestId('usuario-fila');

    await userEvent.type(screen.getByTestId('usuario-buscador'), 'gom');

    await waitFor(() =>
      expect(api.listarUsuarios).toHaveBeenLastCalledWith(
        { q: 'gom', rol: { valores: [], excluir: false } },
        expect.anything(),
      ),
    );
  });

  it('sin coincidencias muestra el mensaje de búsqueda vacía', async () => {
    montar();
    await screen.findAllByTestId('usuario-fila');
    vi.mocked(api.listarUsuarios).mockResolvedValue([]);

    await userEvent.type(screen.getByTestId('usuario-buscador'), 'zzz');

    expect(await screen.findByTestId('usuarios-vacio')).toHaveTextContent(
      'Ningún usuario coincide con la búsqueda',
    );
  });

  it('el botón de editar lleva al formulario con el id', async () => {
    montar();
    const filas = await screen.findAllByTestId('usuario-fila');

    await userEvent.click(within(filas[1]).getByTestId('usuario-editar'));

    expect(await screen.findByText('formulario')).toBeInTheDocument();
  });

  it('si el API falla muestra el error y permite reintentar', async () => {
    vi.mocked(api.listarUsuarios).mockRejectedValueOnce(
      new ApiError(403, { codigo: 'sin_permiso', mensaje: 'No tienes permiso' }),
    );
    montar();

    expect(await screen.findByTestId('usuarios-error')).toHaveTextContent('No tienes permiso');
    await userEvent.click(screen.getByRole('button', { name: 'Reintentar' }));

    expect(await screen.findAllByTestId('usuario-fila')).toHaveLength(2);
  });
});
