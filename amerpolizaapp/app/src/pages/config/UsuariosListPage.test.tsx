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
  vendedor_id: null,
  vendedor: null,
  vendedor_activo: null,
  sin_vendedor: false,
  vendedor_creado: false,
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

function montar(estado: unknown = null) {
  return render(
    <MemoryRouter initialEntries={[{ pathname: '/configuracion/usuarios', state: estado }]}>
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

  it('HU-041 CA-5 · señala al comercial sin vendedor con acceso a completarlo', async () => {
    vi.mocked(api.listarUsuarios).mockResolvedValue([
      ADMIN,
      { ...ASESOR, sin_vendedor: true },
      { ...ASESOR, id: 3, nombre: 'Inés Ficticia', sin_vendedor: true, vendedor_id: 8, vendedor_activo: false },
    ]);
    montar();

    const filas = await screen.findAllByTestId('usuario-fila');
    expect(within(filas[0]).queryByTestId('usuario-sin-vendedor')).not.toBeInTheDocument();
    expect(within(filas[1]).getByTestId('usuario-sin-vendedor')).toHaveTextContent('Sin vendedor');
    expect(within(filas[2]).getByTestId('usuario-sin-vendedor')).toHaveTextContent('Vendedor inactivo');

    await userEvent.click(within(filas[1]).getByTestId('usuario-sin-vendedor'));
    expect(await screen.findByText('formulario')).toBeInTheDocument();
  });

  it('HU-041 · al volver de crear el vendedor avisa completar su comisión', async () => {
    montar({ vendedorCreado: { id: 7, nombre: 'Mateo Ficticio' } });

    const aviso = await screen.findByTestId('aviso-vendedor-creado');
    expect(aviso).toHaveTextContent('Se creó el vendedor Mateo Ficticio; completa su comisión');
    expect(screen.getByTestId('aviso-vendedor-enlace')).toHaveAttribute(
      'href',
      '/configuracion/vendedores/nuevo?id=7',
    );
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
