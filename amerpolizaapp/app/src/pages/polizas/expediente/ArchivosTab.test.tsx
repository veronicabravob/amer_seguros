/** HU-028 — pestaña "Archivos" del detalle de la póliza. */

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../../api/client';
import * as api from '../../../api/expediente';
import ArchivosTab from './ArchivosTab';

vi.mock('../../../api/expediente', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../../api/expediente')>()),
  listarArchivos: vi.fn(),
  subirArchivo: vi.fn(),
  eliminarArchivo: vi.fn(),
}));

const archivo = (extra: Partial<api.ArchivoPoliza> = {}): api.ArchivoPoliza => ({
  id: 3,
  nombre: 'poliza-firmada.pdf',
  tamano: 2048,
  tipo_contenido: 'application/pdf',
  tipo_documento: null,
  tipo_documento_texto: null,
  subido_por: 'Laura Gómez',
  subido_en: new Date().toISOString(),
  ...extra,
});

const pdf = (nombre = 'poliza.pdf', bytes = 10) => new File([new Uint8Array(bytes)], nombre, { type: 'application/pdf' });

function montar(puedeEditar = true) {
  const alCambiar = vi.fn();
  render(<ArchivosTab polizaId={7} puedeEditar={puedeEditar} alCambiar={alCambiar} />);
  return { alCambiar };
}

beforeEach(() => {
  vi.mocked(api.listarArchivos).mockReset().mockResolvedValue([]);
  vi.mocked(api.subirArchivo).mockReset().mockResolvedValue(archivo());
  vi.mocked(api.eliminarArchivo).mockReset().mockResolvedValue(undefined);
});

describe('HU-028 · archivos', () => {
  it('CA-1 · carga el archivo, recarga la lista y avisa al detalle', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.listarArchivos).mockResolvedValueOnce([]).mockResolvedValueOnce([archivo()]);
    const { alCambiar } = montar();
    await screen.findByTestId('archivos-vacio');

    const elegido = pdf();
    await usuario.upload(screen.getByTestId('archivo-carga'), elegido);

    await waitFor(() => expect(api.subirArchivo).toHaveBeenCalledWith(7, elegido, ''));
    const fila = await screen.findByTestId('archivo-fila');
    expect(fila).toHaveTextContent('poliza-firmada.pdf');
    expect(screen.getByTestId('archivo-tamano')).toHaveTextContent('2 KB');
    expect(screen.getByTestId('archivo-autor')).toHaveTextContent('Laura Gómez');
    expect(alCambiar).toHaveBeenCalled();
  });

  it('CA-2 · un formato no permitido se avisa sin llamar al API', async () => {
    const usuario = userEvent.setup({ applyAccept: false });
    montar();
    await screen.findByTestId('archivos-vacio');
    await usuario.upload(screen.getByTestId('archivo-carga'), new File(['MZ'], 'programa.exe'));
    expect(await screen.findByTestId('archivo-error')).toHaveTextContent('PDF, JPG, PNG, DOCX o XLSX');
    expect(api.subirArchivo).not.toHaveBeenCalled();
  });

  it('CA-3 · el error de tamaño del backend se muestra', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.subirArchivo).mockRejectedValue(
      new ApiError(422, { mensaje: 'El archivo supera el tamaño máximo de 70 MB', campo: 'archivo' }),
    );
    montar();
    await screen.findByTestId('archivos-vacio');
    await usuario.upload(screen.getByTestId('archivo-carga'), pdf());
    expect(await screen.findByTestId('archivo-error')).toHaveTextContent('70 MB');
  });

  it('CA-4 · el enlace de descarga apunta al endpoint autenticado', async () => {
    vi.mocked(api.listarArchivos).mockResolvedValue([archivo()]);
    montar(false);
    const enlace = await screen.findByTestId('archivo-descargar');
    expect(enlace).toHaveAttribute('href', '/api/archivos/3/descarga');
    expect(enlace).toHaveAttribute('aria-label', 'Descargar poliza-firmada.pdf');
  });

  it('CA-5 · sin permiso no hay cargar ni eliminar', async () => {
    vi.mocked(api.listarArchivos).mockResolvedValue([archivo()]);
    montar(false);
    await screen.findByTestId('archivo-fila');
    expect(screen.queryByTestId('archivo-eliminar')).not.toBeInTheDocument();
    expect(screen.queryByTestId('btn-cargar-archivo')).not.toBeInTheDocument();
  });

  it('CA-5 · con permiso elimina tras confirmar', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.listarArchivos).mockResolvedValueOnce([archivo()]).mockResolvedValueOnce([]);
    const { alCambiar } = montar();
    await usuario.click(await screen.findByTestId('archivo-eliminar'));
    await usuario.click(screen.getByTestId('btn-confirmar-eliminar-archivo'));
    await waitFor(() => expect(api.eliminarArchivo).toHaveBeenCalledWith(3));
    expect(await screen.findByTestId('archivos-vacio')).toBeInTheDocument();
    expect(alCambiar).toHaveBeenCalled();
  });

  it('un 403 al eliminar se muestra en el modal', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.listarArchivos).mockResolvedValue([archivo()]);
    vi.mocked(api.eliminarArchivo).mockRejectedValue(new ApiError(403, { mensaje: 'Tu rol no tiene permiso para esta operación' }));
    montar();
    await usuario.click(await screen.findByTestId('archivo-eliminar'));
    await usuario.click(screen.getByTestId('btn-confirmar-eliminar-archivo'));
    expect(await screen.findByTestId('archivo-eliminar-error')).toHaveTextContent('permiso');
  });
});

describe('ayudas de archivos', () => {
  it.each([
    [500, '500 B'],
    [2048, '2 KB'],
    [1572864, '1,5 MB'],
  ])('tamanoLegible(%i) → %s', (bytes, texto) => {
    expect(api.tamanoLegible(bytes)).toBe(texto);
  });

  it('validarArchivo', () => {
    expect(api.validarArchivo({ name: 'a.PDF', size: 10 })).toBeNull();
    expect(api.validarArchivo({ name: 'a.png', size: 0 })).toBe('El archivo está vacío');
    expect(api.validarArchivo({ name: 'a.jpg', size: api.TAMANO_MAXIMO_ARCHIVO + 1 })).toContain('70 MB');
    expect(api.validarArchivo({ name: 'a.exe', size: 10 })).toContain('PDF, JPG, PNG, DOCX o XLSX');
  });
});


describe('HU-032 · tipo de documento en los archivos de la póliza', () => {
  it('carga con el tipo elegido y lo muestra en la tabla', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.listarArchivos)
      .mockResolvedValueOnce([])
      .mockResolvedValueOnce([archivo({ tipo_documento: 'tarjeta_propiedad', tipo_documento_texto: 'Tarjeta de propiedad' })]);
    montar();
    await screen.findByTestId('archivos-vacio');

    await usuario.selectOptions(screen.getByTestId('archivo-tipo'), 'tarjeta_propiedad');
    const elegido = pdf('tarjeta.pdf');
    await usuario.upload(screen.getByTestId('archivo-carga'), elegido);

    await waitFor(() => expect(api.subirArchivo).toHaveBeenCalledWith(7, elegido, 'tarjeta_propiedad'));
    expect(await screen.findByTestId('archivo-tipo-documento')).toHaveTextContent('Tarjeta de propiedad');
  });
});
