/** HU-006 — pantallas de los catálogos simples sobre el componente común. */

import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactElement } from 'react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as api from '../../api/parametros';
import AfiliacionPage from './AfiliacionPage';
import CoberturasPage from './CoberturasPage';
import MotivosPage from './MotivosPage';
import SiniestrosPage from './SiniestrosPage';

vi.mock('../../api/parametros', () => ({
  listarCatalogo: vi.fn(),
  crearEnCatalogo: vi.fn(),
  editarEnCatalogo: vi.fn(),
  cambiarEstadoEnCatalogo: vi.fn(),
  eliminarDeCatalogo: vi.fn(),
}));

const base = { activo: true, creado_en: '2025-09-02T12:00:00' };

function montar(pagina: ReactElement) {
  return render(<MemoryRouter>{pagina}</MemoryRouter>);
}

beforeEach(() => {
  for (const fn of Object.values(api)) {
    if (typeof fn === 'function' && 'mockReset' in fn) (fn as ReturnType<typeof vi.fn>).mockReset();
  }
});

describe.each([
  ['coberturas', CoberturasPage, 'cobertura'],
  ['tipos-afiliacion', AfiliacionPage, 'tipo-afiliacion'],
] as const)('catálogo %s', (recurso, Pagina, p) => {
  const pagina = <Pagina />;
  beforeEach(() => {
    vi.mocked(api.listarCatalogo).mockResolvedValue([
      { id: 1, nombre: 'Alfa', ...base },
      { id: 2, nombre: 'Beta', ...base, activo: false },
    ]);
  });

  it('lista los elementos con la fecha de creación y la marca de inactivo', async () => {
    montar(pagina);

    const filas = await screen.findAllByTestId(`${p}-fila`);
    expect(filas).toHaveLength(2);
    expect(within(filas[0]).getByTestId(`${p}-fecha`)).toHaveTextContent('02 Sep 2025');
    expect(within(filas[0]).queryByTestId(`${p}-inactivo`)).toBeNull();
    expect(within(filas[1]).getByTestId(`${p}-inactivo`)).toHaveTextContent('Inactivo');
    expect(api.listarCatalogo).toHaveBeenCalledWith(recurso, '', expect.anything());
  });

  it('CA-1 · crea desde el modal y recarga', async () => {
    vi.mocked(api.crearEnCatalogo).mockResolvedValue({ id: 3, nombre: 'Gamma', ...base });
    montar(pagina);
    await screen.findAllByTestId(`${p}-fila`);

    await userEvent.click(screen.getByTestId(`btn-crear-${p}`));
    await userEvent.type(screen.getByTestId(`${p}-nombre`), 'Gamma');
    await userEvent.click(screen.getByTestId(`btn-guardar-${p}`));

    await waitFor(() => expect(screen.queryByTestId(`btn-guardar-${p}`)).toBeNull());
    expect(api.crearEnCatalogo).toHaveBeenCalledWith(recurso, { nombre: 'Gamma' });
    expect(api.listarCatalogo).toHaveBeenCalledTimes(2);
  });

  it('CA-2 · muestra el error bajo el nombre y no cierra', async () => {
    vi.mocked(api.crearEnCatalogo).mockRejectedValue(
      new ApiError(409, { codigo: 'nombre_duplicado', mensaje: 'Ya existe con ese nombre', campo: 'nombre' }),
    );
    montar(pagina);
    await screen.findAllByTestId(`${p}-fila`);

    await userEvent.click(screen.getByTestId(`btn-crear-${p}`));
    await userEvent.type(screen.getByTestId(`${p}-nombre`), 'alfa');
    await userEvent.click(screen.getByTestId(`btn-guardar-${p}`));

    expect(await screen.findByTestId(`${p}-nombre-error`)).toHaveTextContent('Ya existe con ese nombre');
    expect(screen.getByTestId(`${p}-nombre`)).toHaveAttribute('aria-invalid', 'true');
  });

  it('CA-6 · cancelar no crea nada', async () => {
    montar(pagina);
    await screen.findAllByTestId(`${p}-fila`);

    await userEvent.click(screen.getByTestId(`btn-crear-${p}`));
    await userEvent.type(screen.getByTestId(`${p}-nombre`), 'Gamma');
    await userEvent.click(screen.getByRole('button', { name: 'Cancelar' }));

    expect(screen.queryByTestId(`${p}-nombre`)).toBeNull();
    expect(api.crearEnCatalogo).not.toHaveBeenCalled();
    expect(api.listarCatalogo).toHaveBeenCalledTimes(1);
  });

  it('edita, inactiva y recarga', async () => {
    vi.mocked(api.editarEnCatalogo).mockResolvedValue({ id: 1, nombre: 'Alfa 2', ...base });
    vi.mocked(api.cambiarEstadoEnCatalogo).mockResolvedValue({ id: 1, nombre: 'Alfa 2', ...base, activo: false });
    montar(pagina);
    const filas = await screen.findAllByTestId(`${p}-fila`);

    await userEvent.click(within(filas[0]).getByTestId(`${p}-editar`));
    await userEvent.clear(screen.getByTestId(`${p}-nombre`));
    await userEvent.type(screen.getByTestId(`${p}-nombre`), 'Alfa 2');
    await userEvent.click(screen.getByRole('switch'));
    await userEvent.click(screen.getByTestId(`btn-guardar-${p}`));

    await waitFor(() => expect(api.cambiarEstadoEnCatalogo).toHaveBeenCalledWith(recurso, 1, false));
    expect(api.editarEnCatalogo).toHaveBeenCalledWith(recurso, 1, { nombre: 'Alfa 2' });
  });

  it('RN-3 · muestra por qué no se puede eliminar', async () => {
    vi.mocked(api.eliminarDeCatalogo).mockRejectedValue(
      new ApiError(409, { codigo: 'en_uso', mensaje: 'Está en uso. Inactívalo en su lugar.' }),
    );
    montar(pagina);
    const filas = await screen.findAllByTestId(`${p}-fila`);

    await userEvent.click(within(filas[0]).getByTestId(`${p}-eliminar`));
    await userEvent.click(screen.getByTestId(`btn-confirmar-eliminar-${p}`));

    expect(await screen.findByTestId(`${p}-eliminar-error`)).toHaveTextContent('Inactívalo');
  });

  it('elimina y recarga', async () => {
    vi.mocked(api.eliminarDeCatalogo).mockResolvedValue(undefined);
    montar(pagina);
    const filas = await screen.findAllByTestId(`${p}-fila`);

    await userEvent.click(within(filas[1]).getByTestId(`${p}-eliminar`));
    await userEvent.click(screen.getByTestId(`btn-confirmar-eliminar-${p}`));

    await waitFor(() => expect(api.listarCatalogo).toHaveBeenCalledTimes(2));
    expect(api.eliminarDeCatalogo).toHaveBeenCalledWith(recurso, 2);
  });
});

describe('motivos de estado de póliza', () => {
  it('CA-4 · muestra las marcas y envía las elegidas', async () => {
    const motivo: api.MotivoPoliza = {
      id: 1,
      nombre: 'Vendió el objeto',
      cancelacion: true,
      no_renovacion: false,
      anexo: false,
      ...base,
    };
    vi.mocked(api.listarCatalogo).mockResolvedValue([motivo]);
    vi.mocked(api.crearEnCatalogo).mockResolvedValue({ id: 2, nombre: 'Prórroga', ...base });
    montar(<MotivosPage />);

    const fila = (await screen.findAllByTestId('motivo-fila'))[0];
    expect(within(fila).getByTestId('motivo-marca-cancelacion')).toHaveAttribute('data-activa', 'true');
    expect(within(fila).getByTestId('motivo-marca-anexo')).toHaveAttribute('data-activa', 'false');

    await userEvent.click(screen.getByTestId('btn-crear-motivo'));
    await userEvent.type(screen.getByTestId('motivo-nombre'), 'Prórroga');
    await userEvent.click(within(screen.getByTestId('motivo-switch-anexo')).getByRole('switch'));
    await userEvent.click(screen.getByTestId('btn-guardar-motivo'));

    await waitFor(() =>
      expect(api.crearEnCatalogo).toHaveBeenCalledWith('motivos', {
        nombre: 'Prórroga',
        cancelacion: false,
        no_renovacion: false,
        anexo: true,
      }),
    );
  });

  it('muestra el error de marcas', async () => {
    vi.mocked(api.listarCatalogo).mockResolvedValue([]);
    vi.mocked(api.crearEnCatalogo).mockRejectedValue(
      new ApiError(422, { mensaje: 'Marca al menos una acción', campo: 'cancelacion' }),
    );
    montar(<MotivosPage />);
    await screen.findByText(/No hay motivos/);

    await userEvent.click(screen.getByTestId('btn-crear-motivo'));
    await userEvent.type(screen.getByTestId('motivo-nombre'), 'Sin acción');
    await userEvent.click(screen.getByTestId('btn-guardar-motivo'));

    expect(await screen.findByTestId('motivo-marcas-error')).toHaveTextContent('Marca al menos una acción');
  });
});

describe('estados de siniestro', () => {
  it('CA-5 · muestra la muestra de color y envía el color elegido', async () => {
    const pagado: api.EstadoSiniestro = { id: 1, nombre: 'Pagado', color: '#0E9F6E', ...base };
    vi.mocked(api.listarCatalogo).mockResolvedValue([pagado]);
    vi.mocked(api.crearEnCatalogo).mockResolvedValue({ id: 2, nombre: 'Objetado', ...base });
    montar(<SiniestrosPage />);

    expect(await screen.findByTestId('estado-siniestro-color')).toHaveAttribute('data-color', '#0E9F6E');
    expect(screen.getByTestId('estado-siniestro-etiqueta')).toHaveTextContent('Pagado');

    await userEvent.click(screen.getByTestId('btn-crear-estado-siniestro'));
    await userEvent.type(screen.getByTestId('estado-siniestro-nombre'), 'Objetado');
    await userEvent.click(screen.getByRole('radio', { name: '#DC2F3B' }));
    await userEvent.click(screen.getByTestId('btn-guardar-estado-siniestro'));

    await waitFor(() =>
      expect(api.crearEnCatalogo).toHaveBeenCalledWith('estados-siniestro', { nombre: 'Objetado', color: '#DC2F3B' }),
    );
  });

  it('ofrece reintentar si el listado falla', async () => {
    vi.mocked(api.listarCatalogo)
      .mockRejectedValueOnce(new ApiError(500, { mensaje: 'Falló el servidor' }))
      .mockResolvedValue([]);
    montar(<SiniestrosPage />);

    expect(await screen.findByRole('alert')).toHaveTextContent('Falló el servidor');
    await userEvent.click(screen.getByRole('button', { name: 'Reintentar' }));

    expect(await screen.findByText(/No hay estados/)).toBeInTheDocument();
  });
});
