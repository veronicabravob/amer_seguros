/** HU-005 D13 — pantalla de ramos principales sobre el componente común de catálogos. */

import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as api from '../../api/parametros';
import RamosPrincipalesPage from './RamosPrincipalesPage';

vi.mock('../../api/parametros', () => ({
  listarCatalogo: vi.fn(),
  crearEnCatalogo: vi.fn(),
  editarEnCatalogo: vi.fn(),
  cambiarEstadoEnCatalogo: vi.fn(),
  eliminarDeCatalogo: vi.fn(),
}));

const base = { activo: true, creado_en: '2026-11-28T12:00:00' };
const AUTOS: api.RamoPrincipal = {
  id: 1,
  nombre: 'Autos/Vehículos',
  admite_beneficiario_oneroso: true,
  ramos: 3,
  ...base,
};
const HOGAR: api.RamoPrincipal = {
  id: 2,
  nombre: 'Hogar',
  admite_beneficiario_oneroso: false,
  ramos: 0,
  ...base,
};

function montar() {
  return render(
    <MemoryRouter>
      <RamosPrincipalesPage />
    </MemoryRouter>,
  );
}

beforeEach(() => {
  for (const fn of Object.values(api)) {
    if (typeof fn === 'function' && 'mockReset' in fn) (fn as ReturnType<typeof vi.fn>).mockReset();
  }
  vi.mocked(api.listarCatalogo).mockResolvedValue([AUTOS, HOGAR]);
});

describe('ramos principales', () => {
  it('lista cada línea con su marca de beneficiario oneroso y cuántos ramos la usan', async () => {
    montar();

    const filas = await screen.findAllByTestId('ramo-principal-fila');
    expect(filas).toHaveLength(2);
    expect(within(filas[0]).getByTestId('ramo-principal-fila-nombre')).toHaveTextContent('Autos/Vehículos');
    expect(within(filas[0]).getByTestId('ramo-principal-oneroso')).toHaveAttribute('data-activa', 'true');
    expect(within(filas[1]).getByTestId('ramo-principal-oneroso')).toHaveAttribute('data-activa', 'false');
    expect(within(filas[0]).getByTestId('ramo-principal-ramos')).toHaveTextContent('3');
    expect(api.listarCatalogo).toHaveBeenCalledWith('ramos-principales', '', expect.anything());
  });

  it('crea una línea con la marca de beneficiario oneroso encendida', async () => {
    vi.mocked(api.crearEnCatalogo).mockResolvedValue({ id: 3, nombre: 'Arrendamiento', ...base });
    montar();
    await screen.findAllByTestId('ramo-principal-fila');

    await userEvent.click(screen.getByTestId('btn-crear-ramo-principal'));
    await userEvent.type(screen.getByTestId('ramo-principal-nombre'), 'Arrendamiento');
    await userEvent.click(within(screen.getByTestId('ramo-principal-switch-oneroso')).getByRole('switch'));
    await userEvent.click(screen.getByTestId('btn-guardar-ramo-principal'));

    await waitFor(() =>
      expect(api.crearEnCatalogo).toHaveBeenCalledWith('ramos-principales', {
        nombre: 'Arrendamiento',
        admite_beneficiario_oneroso: true,
      }),
    );
    await waitFor(() => expect(api.listarCatalogo).toHaveBeenCalledTimes(2));
  });

  it('al inactivar una línea con ramos advierte que siguen funcionando, y la inactiva', async () => {
    vi.mocked(api.editarEnCatalogo).mockResolvedValue(AUTOS);
    vi.mocked(api.cambiarEstadoEnCatalogo).mockResolvedValue({ ...AUTOS, activo: false });
    montar();
    const filas = await screen.findAllByTestId('ramo-principal-fila');

    await userEvent.click(within(filas[0]).getByTestId('ramo-principal-editar'));
    expect(screen.queryByTestId('ramo-principal-aviso-inactivar')).toBeNull();
    const activo = screen.getAllByRole('switch').at(-1)!;
    await userEvent.click(activo);

    expect(screen.getByTestId('ramo-principal-aviso-inactivar')).toHaveTextContent(
      '3 ramos la usan: seguirán funcionando, pero no podrás elegir esta línea en ramos nuevos.',
    );
    await userEvent.click(screen.getByTestId('btn-guardar-ramo-principal'));

    await waitFor(() =>
      expect(api.cambiarEstadoEnCatalogo).toHaveBeenCalledWith('ramos-principales', 1, false),
    );
  });

  it('una línea sin ramos se inactiva sin advertencia', async () => {
    montar();
    const filas = await screen.findAllByTestId('ramo-principal-fila');

    await userEvent.click(within(filas[1]).getByTestId('ramo-principal-editar'));
    await userEvent.click(screen.getAllByRole('switch').at(-1)!);

    expect(screen.queryByTestId('ramo-principal-aviso-inactivar')).toBeNull();
  });

  it('el 409 al eliminar una línea en uso se muestra en el modal', async () => {
    vi.mocked(api.eliminarDeCatalogo).mockRejectedValue(
      new ApiError(409, {
        codigo: 'en_uso',
        mensaje: 'No se puede eliminar: está en uso en 3 registros. Inactívalo en su lugar.',
      }),
    );
    montar();
    const filas = await screen.findAllByTestId('ramo-principal-fila');

    await userEvent.click(within(filas[0]).getByTestId('ramo-principal-eliminar'));
    await userEvent.click(screen.getByTestId('btn-confirmar-eliminar-ramo-principal'));

    expect(await screen.findByTestId('ramo-principal-eliminar-error')).toHaveTextContent('Inactívalo');
  });
});
