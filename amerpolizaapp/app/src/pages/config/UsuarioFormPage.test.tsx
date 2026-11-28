/** HU-019 — formulario de alta y edición de cuentas (CA-1, CA-2, CA-4, CA-5, CA-6). */

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as sedes from '../../api/sedes';
import * as api from '../../api/usuarios';
import UsuarioFormPage from './UsuarioFormPage';

vi.mock('../../api/sedes', () => ({ listarSedes: vi.fn() }));
vi.mock('../../api/usuarios', async (original) => ({
  ...(await original<typeof import('../../api/usuarios')>()),
  obtenerUsuario: vi.fn(),
  crearUsuario: vi.fn(),
  editarUsuario: vi.fn(),
  cambiarEstadoUsuario: vi.fn(),
}));

const SEDE = {
  id: 2,
  nombre: 'Tunja',
  correo: 'tunja@amerseguros.com',
  telefono: '',
  direccion: '',
  ciudad: 'Tunja',
  es_principal: false,
  usuarios: 1,
  creado_en: '2026-11-10T10:00:00Z',
};
const SEDE_2 = { ...SEDE, id: 3, nombre: 'Sogamoso', ciudad: 'Sogamoso' };

const EXISTENTE: api.UsuarioApi = {
  id: 9,
  nombre: 'Carlos Pérez',
  correo: 'carlos@amerseguros.com',
  nombre_usuario: 'cperez',
  telefono: '',
  rol: 'Asesor comercial',
  sede_id: 2,
  sede: 'Tunja',
  estado: 'Activo',
  activo: true,
  iniciales: 'CP',
  creado_en: '2026-11-10T10:00:00Z',
};

function montar(ruta = '/configuracion/usuarios/nuevo') {
  return render(
    <MemoryRouter initialEntries={[ruta]}>
      <Routes>
        <Route path="/configuracion/usuarios/nuevo" element={<UsuarioFormPage />} />
        <Route path="/configuracion/usuarios" element={<div>listado</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

async function llenarAlta(confirmacion = 'Clave2026') {
  await userEvent.type(screen.getByTestId('campo-nombre'), 'Laura Gómez');
  await userEvent.type(screen.getByTestId('campo-correo'), 'laura@amerseguros.com');
  await userEvent.selectOptions(screen.getByTestId('campo-rol'), 'Cobros');
  await screen.findByRole('option', { name: 'Tunja' });
  await userEvent.selectOptions(screen.getByTestId('campo-sede_id'), '2');
  await userEvent.type(screen.getByTestId('campo-nombre_usuario'), 'lgomez');
  await userEvent.type(screen.getByTestId('campo-password'), 'Clave2026');
  await userEvent.type(screen.getByTestId('campo-password_confirmacion'), confirmacion);
}

beforeEach(() => {
  vi.mocked(sedes.listarSedes).mockReset().mockResolvedValue([SEDE, SEDE_2]);
  vi.mocked(api.obtenerUsuario).mockReset().mockResolvedValue(EXISTENTE);
  vi.mocked(api.crearUsuario).mockReset();
  vi.mocked(api.editarUsuario).mockReset();
  vi.mocked(api.cambiarEstadoUsuario).mockReset();
});

describe('alta', () => {
  it('HU-019 · sin datos marca los obligatorios y no llama al API', async () => {
    montar();

    await userEvent.click(screen.getByTestId('btn-guardar-usuario'));

    for (const campo of ['nombre', 'correo', 'nombre_usuario', 'rol', 'sede_id', 'password']) {
      expect(screen.getByTestId(`error-${campo}`)).toHaveTextContent('Este campo es obligatorio');
    }
    expect(api.crearUsuario).not.toHaveBeenCalled();
  });

  it('HU-019 CA-1 · crea la cuenta activa y vuelve al listado', async () => {
    vi.mocked(api.crearUsuario).mockResolvedValue({ ...EXISTENTE, id: 10 });
    montar();
    await llenarAlta();

    await userEvent.click(screen.getByTestId('btn-guardar-usuario'));

    expect(await screen.findByText('listado')).toBeInTheDocument();
    expect(api.crearUsuario).toHaveBeenCalledWith(
      expect.objectContaining({
        nombre: 'Laura Gómez',
        rol: 'Cobros',
        sede_id: '2',
        password: 'Clave2026',
      }),
      true,
    );
  });

  it('HU-019 · el interruptor permite crear la cuenta inactiva', async () => {
    vi.mocked(api.crearUsuario).mockResolvedValue({ ...EXISTENTE, id: 10, activo: false });
    montar();
    await llenarAlta();

    await userEvent.click(screen.getByRole('switch'));
    await userEvent.click(screen.getByTestId('btn-guardar-usuario'));

    await waitFor(() => expect(api.crearUsuario).toHaveBeenCalledWith(expect.anything(), false));
  });

  it('HU-019 CA-2 · confirmación distinta marca el campo y no crea la cuenta', async () => {
    montar();
    await llenarAlta('Distinta2026');

    await userEvent.click(screen.getByTestId('btn-guardar-usuario'));

    expect(screen.getByTestId('error-password_confirmacion')).toHaveTextContent(
      'La confirmación no coincide con la contraseña',
    );
    expect(api.crearUsuario).not.toHaveBeenCalled();
  });

  it('HU-019 CA-4 · el correo repetido que responde el API se marca en su campo', async () => {
    vi.mocked(api.crearUsuario).mockRejectedValue(
      new ApiError(409, {
        codigo: 'correo_duplicado',
        mensaje: 'Ya existe una cuenta con ese correo',
        campo: 'correo',
      }),
    );
    montar();
    await llenarAlta();

    await userEvent.click(screen.getByTestId('btn-guardar-usuario'));

    expect(await screen.findByTestId('error-correo')).toHaveTextContent(
      'Ya existe una cuenta con ese correo',
    );
    expect(screen.queryByText('listado')).not.toBeInTheDocument();
  });

  it('un error sin campo se muestra como error general', async () => {
    vi.mocked(api.crearUsuario).mockRejectedValue(
      new ApiError(500, { codigo: 'error', mensaje: 'Falla del servidor' }),
    );
    montar();
    await llenarAlta();

    await userEvent.click(screen.getByTestId('btn-guardar-usuario'));

    expect(await screen.findByTestId('usuario-error')).toHaveTextContent('Falla del servidor');
  });

  it('cambiar la contraseña limpia el error de la confirmación', async () => {
    montar();
    await llenarAlta('Distinta2026');
    await userEvent.click(screen.getByTestId('btn-guardar-usuario'));

    await userEvent.type(screen.getByTestId('campo-password'), 'x');

    expect(screen.queryByTestId('error-password_confirmacion')).not.toBeInTheDocument();
  });
});

describe('edición', () => {
  it('HU-019 · precarga la cuenta y guarda el cambio de sede sin contraseña', async () => {
    vi.mocked(api.editarUsuario).mockResolvedValue({ ...EXISTENTE, sede_id: 3, sede: 'Sogamoso' });
    montar('/configuracion/usuarios/nuevo?id=9');

    expect(await screen.findByDisplayValue('Carlos Pérez')).toBeInTheDocument();
    expect(screen.getByText('Editar usuario')).toBeInTheDocument();
    await screen.findByRole('option', { name: 'Sogamoso' });
    await userEvent.selectOptions(screen.getByTestId('campo-sede_id'), '3');
    await userEvent.click(screen.getByTestId('btn-guardar-usuario'));

    expect(await screen.findByText('listado')).toBeInTheDocument();
    expect(api.editarUsuario).toHaveBeenCalledWith(
      9,
      expect.objectContaining({ sede_id: '3', password: '' }),
    );
    expect(api.obtenerUsuario).toHaveBeenCalledWith(9, expect.anything());
  });

  it('HU-019 CA-5 · desactivar cambia el estado de la cuenta', async () => {
    vi.mocked(api.cambiarEstadoUsuario).mockResolvedValue({
      ...EXISTENTE,
      activo: false,
      estado: 'Inactivo',
    });
    montar('/configuracion/usuarios/nuevo?id=9');
    await screen.findByDisplayValue('Carlos Pérez');

    await userEvent.click(screen.getByTestId('btn-estado-usuario'));

    await waitFor(() => expect(screen.getByTestId('btn-estado-usuario')).toHaveTextContent('Activar'));
    expect(api.cambiarEstadoUsuario).toHaveBeenCalledWith(9, false);
    expect(screen.getByTestId('usuario-subtitulo')).toHaveTextContent('Cuenta inactiva');
  });

  it('HU-019 CA-6 · el único administrador activo no se desactiva y se muestra el motivo', async () => {
    vi.mocked(api.obtenerUsuario).mockResolvedValue({ ...EXISTENTE, rol: 'Administrador' });
    vi.mocked(api.cambiarEstadoUsuario).mockRejectedValue(
      new ApiError(409, {
        codigo: 'ultimo_administrador',
        mensaje: 'Es el único administrador activo',
        campo: 'activo',
      }),
    );
    montar('/configuracion/usuarios/nuevo?id=9');
    await screen.findByDisplayValue('Carlos Pérez');

    await userEvent.click(screen.getByTestId('btn-estado-usuario'));

    expect(await screen.findByTestId('usuario-error')).toHaveTextContent(
      'Es el único administrador activo',
    );
    expect(screen.getByTestId('btn-estado-usuario')).toHaveTextContent('Desactivar');
  });

  it('si la cuenta no existe muestra el error de carga', async () => {
    vi.mocked(api.obtenerUsuario).mockRejectedValue(
      new ApiError(404, { codigo: 'no_encontrado', mensaje: 'El usuario no existe' }),
    );
    montar('/configuracion/usuarios/nuevo?id=99');

    expect(await screen.findByTestId('usuario-error')).toHaveTextContent('El usuario no existe');
  });
});
