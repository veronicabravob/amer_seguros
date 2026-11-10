/** HU-007 — pantalla de sedes conectada al API. */

import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as api from '../../api/sedes';
import SedesPage from './SedesPage';

vi.mock('../../api/sedes', () => ({
  listarSedes: vi.fn(),
  crearSede: vi.fn(),
  editarSede: vi.fn(),
  eliminarSede: vi.fn(),
  marcarSedePrincipal: vi.fn(),
}));

const duitama: api.SedeApi = {
  id: 1,
  nombre: 'Duitama',
  correo: 'principal@amerseguros.com',
  telefono: '+57 (608) 700 1001',
  direccion: 'Cra 15 # 10-20',
  ciudad: 'Duitama',
  es_principal: true,
  usuarios: 3,
  creado_en: '2026-11-10T10:00:00Z',
};
const tunja: api.SedeApi = { ...duitama, id: 2, nombre: 'Tunja', ciudad: 'Tunja', es_principal: false, usuarios: 1 };

function montar() {
  return render(
    <MemoryRouter>
      <SedesPage />
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.mocked(api.listarSedes).mockReset().mockResolvedValue([duitama, tunja]);
  vi.mocked(api.crearSede).mockReset();
  vi.mocked(api.editarSede).mockReset();
  vi.mocked(api.eliminarSede).mockReset();
});

describe('SedesPage', () => {
  it('lista las sedes del API con la etiqueta PRINCIPAL y el conteo calculado', async () => {
    montar();

    const filas = await screen.findAllByTestId('sede-fila');
    expect(filas).toHaveLength(2);
    expect(within(filas[0]).getByTestId('sede-principal')).toHaveTextContent('PRINCIPAL');
    expect(within(filas[0]).getByTestId('sede-usuarios')).toHaveTextContent('3');
    expect(within(filas[1]).queryByTestId('sede-principal')).toBeNull();
  });

  it('consulta el API con el texto del buscador', async () => {
    montar();
    await screen.findAllByTestId('sede-fila');

    await userEvent.type(screen.getByTestId('sede-buscador'), 'tun');

    await waitFor(() => expect(api.listarSedes).toHaveBeenLastCalledWith('tun', expect.anything()));
  });

  it('crea una sede y recarga el listado', async () => {
    vi.mocked(api.crearSede).mockResolvedValue({ ...tunja, id: 3, nombre: 'Sogamoso' });
    montar();
    await screen.findAllByTestId('sede-fila');

    await userEvent.click(screen.getByTestId('btn-crear-sede'));
    await userEvent.type(screen.getByTestId('sede-nombre'), 'Sogamoso');
    await userEvent.type(screen.getByTestId('sede-correo'), 'sogamoso@amerseguros.com');
    await userEvent.click(screen.getByRole('switch'));
    await userEvent.click(screen.getByTestId('btn-guardar-sede'));

    await waitFor(() => expect(screen.queryByTestId('btn-guardar-sede')).toBeNull());
    expect(api.crearSede).toHaveBeenCalledWith(
      expect.objectContaining({ nombre: 'Sogamoso', correo: 'sogamoso@amerseguros.com', es_principal: true }),
    );
    expect(api.listarSedes).toHaveBeenCalledTimes(2);
  });

  it('marca el campo con el error del API y no cierra el modal', async () => {
    vi.mocked(api.crearSede).mockRejectedValue(
      new ApiError(422, { codigo: 'entrada_invalida', mensaje: 'Correo inválido', campo: 'correo' }),
    );
    montar();
    await screen.findAllByTestId('sede-fila');

    await userEvent.click(screen.getByTestId('btn-crear-sede'));
    await userEvent.click(screen.getByTestId('btn-guardar-sede'));

    expect(await screen.findByTestId('sede-correo-error')).toHaveTextContent('Correo inválido');
    expect(screen.getByTestId('sede-correo')).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByTestId('btn-guardar-sede')).toBeInTheDocument();
  });

  it('muestra un error general cuando no viene campo', async () => {
    vi.mocked(api.editarSede).mockRejectedValue(new ApiError(0, { mensaje: 'Sin conexión' }));
    montar();
    const filas = await screen.findAllByTestId('sede-fila');

    await userEvent.click(within(filas[1]).getByTestId('sede-editar'));
    expect(screen.getByTestId('sede-nombre')).toHaveValue('Tunja');
    await userEvent.click(screen.getByTestId('btn-guardar-sede'));

    expect(await screen.findByTestId('sede-error')).toHaveTextContent('Sin conexión');
    expect(api.editarSede).toHaveBeenCalledWith(2, expect.objectContaining({ nombre: 'Tunja' }));
  });

  it('muestra cuántos usuarios hay que reasignar cuando el borrado se rechaza', async () => {
    vi.mocked(api.eliminarSede).mockRejectedValue(
      new ApiError(409, {
        codigo: 'sede_con_usuarios',
        mensaje: 'La sede tiene 1 usuario asignado: reasígnalos antes de eliminarla',
      }),
    );
    montar();
    const filas = await screen.findAllByTestId('sede-fila');

    await userEvent.click(within(filas[1]).getByTestId('sede-eliminar'));
    await userEvent.click(screen.getByTestId('btn-confirmar-eliminar-sede'));

    expect(await screen.findByTestId('sede-eliminar-error')).toHaveTextContent('1 usuario asignado');
  });

  it('elimina una sede y recarga', async () => {
    vi.mocked(api.eliminarSede).mockResolvedValue(undefined);
    montar();
    const filas = await screen.findAllByTestId('sede-fila');

    await userEvent.click(within(filas[1]).getByTestId('sede-eliminar'));
    await userEvent.click(screen.getByTestId('btn-confirmar-eliminar-sede'));

    await waitFor(() => expect(api.listarSedes).toHaveBeenCalledTimes(2));
    expect(api.eliminarSede).toHaveBeenCalledWith(2);
  });

  it('ofrece reintentar si el listado falla', async () => {
    vi.mocked(api.listarSedes).mockRejectedValueOnce(new ApiError(500, { mensaje: 'Falló el servidor' }));
    montar();

    expect(await screen.findByRole('alert')).toHaveTextContent('Falló el servidor');
    await userEvent.click(screen.getByRole('button', { name: 'Reintentar' }));

    expect(await screen.findAllByTestId('sede-fila')).toHaveLength(2);
  });
});
