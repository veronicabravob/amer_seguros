/** HU-031 — sección "Archivos del cliente" de la ficha. */

import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as api from '../../api/clientes';
import * as archivosApi from '../../api/archivosCliente';
import { ConSesion } from '../../test/sesion';
import { usuarioDePrueba } from '../../test/usuario';
import ClienteDetailPage from './ClienteDetailPage';

vi.mock('../../api/clientes', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/clientes')>()),
  obtenerCliente: vi.fn(),
  polizasDelCliente: vi.fn(),
  actividadDelCliente: vi.fn(),
}));

vi.mock('../../api/archivosCliente', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/archivosCliente')>()),
  listarArchivosCliente: vi.fn(),
  subirArchivoCliente: vi.fn(),
  eliminarArchivoCliente: vi.fn(),
}));

const archivo = (extra: Partial<archivosApi.ArchivoCliente> = {}): archivosApi.ArchivoCliente => ({
  id: 9,
  nombre: 'rut.pdf',
  tamano: 2048,
  tipo_contenido: 'application/pdf',
  tipo_documento: 'rut',
  tipo_documento_texto: 'RUT',
  subido_por: 'Laura Gómez',
  subido_en: new Date().toISOString(),
  ...extra,
});

const pdf = (nombre = 'rut.pdf') => new File([new Uint8Array(10)], nombre, { type: 'application/pdf' });

function montar(rol = 'Técnico') {
  return render(
    <ConSesion usuario={usuarioDePrueba(rol)}>
      <MemoryRouter initialEntries={['/clientes/4']}>
        <Routes>
          <Route path="/clientes/:id" element={<ClienteDetailPage />} />
        </Routes>
      </MemoryRouter>
    </ConSesion>,
  );
}

beforeEach(() => {
  vi.mocked(api.obtenerCliente)
    .mockReset()
    .mockResolvedValue({
      ...api.clienteVacio('Persona'),
      id: 4,
      tipo: 'Persona',
      nombre: 'Ana Prueba',
      documento: '10000001',
      estado: 'Cliente',
      es_borrador: false,
      polizas: 0,
    } as api.ClienteFicha);
  vi.mocked(api.polizasDelCliente).mockReset().mockResolvedValue([]);
  vi.mocked(api.actividadDelCliente).mockReset().mockResolvedValue([]);
  vi.mocked(archivosApi.listarArchivosCliente).mockReset().mockResolvedValue([]);
  vi.mocked(archivosApi.subirArchivoCliente).mockReset().mockResolvedValue(archivo());
  vi.mocked(archivosApi.eliminarArchivoCliente).mockReset().mockResolvedValue(undefined);
});

describe('HU-031 · archivos del cliente', () => {
  it('CA-1 y CA-6 · carga con tipo de documento, actualiza lista, contador y actividad', async () => {
    const usuario = userEvent.setup();
    vi.mocked(archivosApi.listarArchivosCliente).mockResolvedValueOnce([]).mockResolvedValueOnce([archivo()]);
    montar();
    const seccion = await screen.findByTestId('cliente-archivos');
    expect(await within(seccion).findByTestId('archivos-vacio')).toHaveTextContent('Este cliente aún no tiene archivos');
    expect(within(seccion).getByTestId('archivos-contador')).toHaveTextContent('0');
    const llamadasActividad = vi.mocked(api.actividadDelCliente).mock.calls.length;

    await usuario.selectOptions(within(seccion).getByTestId('archivo-tipo'), 'rut');
    const elegido = pdf();
    await usuario.upload(within(seccion).getByTestId('archivo-carga'), elegido);

    await waitFor(() => expect(archivosApi.subirArchivoCliente).toHaveBeenCalledWith(4, elegido, 'rut'));
    const fila = await within(seccion).findByTestId('archivo-fila');
    expect(fila).toHaveTextContent('rut.pdf');
    expect(within(fila).getByTestId('archivo-tipo-documento')).toHaveTextContent('RUT');
    expect(within(fila).getByTestId('archivo-tamano')).toHaveTextContent('2 KB');
    expect(within(fila).getByTestId('archivo-autor')).toHaveTextContent('Laura Gómez');
    expect(within(seccion).getByTestId('archivos-contador')).toHaveTextContent('1');
    expect(vi.mocked(api.actividadDelCliente).mock.calls.length).toBeGreaterThan(llamadasActividad);
    expect(within(seccion).getByTestId('archivo-tipo')).toHaveValue('');
  });

  it('CA-6 · la lista de tipos es la fija', async () => {
    montar();
    const selector = await screen.findByTestId('archivo-tipo');
    const opciones = within(selector).getAllByRole('option').map((o) => o.textContent);
    expect(opciones).toEqual([
      'Tipo de documento (opcional)',
      'Cédula',
      'RUT',
      'Cámara de comercio',
      'Autorización de datos',
      'Otro',
    ]);
  });

  it('CA-2 · un formato no permitido se avisa sin llamar al API', async () => {
    const usuario = userEvent.setup({ applyAccept: false });
    montar();
    await screen.findByTestId('archivos-vacio');
    await usuario.upload(screen.getByTestId('archivo-carga'), new File(['MZ'], 'programa.exe'));
    expect(await screen.findByTestId('archivo-error')).toHaveTextContent('PDF, JPG, PNG, DOCX o XLSX');
    expect(archivosApi.subirArchivoCliente).not.toHaveBeenCalled();
  });

  it('CA-3 · el error de tamaño del backend se muestra', async () => {
    const usuario = userEvent.setup();
    vi.mocked(archivosApi.subirArchivoCliente).mockRejectedValue(
      new ApiError(422, { mensaje: 'El archivo supera el tamaño máximo de 70 MB', campo: 'archivo' }),
    );
    montar();
    await screen.findByTestId('archivos-vacio');
    await usuario.upload(screen.getByTestId('archivo-carga'), pdf());
    expect(await screen.findByTestId('archivo-error')).toHaveTextContent('70 MB');
  });

  it('CA-4 · el enlace de descarga apunta al endpoint autenticado del cliente', async () => {
    vi.mocked(archivosApi.listarArchivosCliente).mockResolvedValue([archivo()]);
    montar();
    const enlace = await screen.findByTestId('archivo-descargar');
    expect(enlace.getAttribute('href')).toMatch(/\/api\/clientes\/4\/archivos\/9\/descarga$/);
    expect(enlace).toHaveAttribute('download', 'rut.pdf');
  });

  it('CA-5 · el Técnico elimina con confirmación', async () => {
    const usuario = userEvent.setup();
    vi.mocked(archivosApi.listarArchivosCliente).mockResolvedValueOnce([archivo()]).mockResolvedValueOnce([]);
    montar();
    await usuario.click(await screen.findByTestId('archivo-eliminar'));
    await usuario.click(screen.getByTestId('btn-confirmar-eliminar-archivo'));
    await waitFor(() => expect(archivosApi.eliminarArchivoCliente).toHaveBeenCalledWith(4, 9));
    expect(await screen.findByTestId('archivos-vacio')).toBeInTheDocument();
    expect(screen.getByTestId('archivos-contador')).toHaveTextContent('0');
  });

  it('CA-5 · el asesor comercial consulta y descarga pero no carga ni elimina (HU-049)', async () => {
    vi.mocked(archivosApi.listarArchivosCliente).mockResolvedValue([archivo()]);
    montar('Asesor comercial');
    expect(await screen.findByTestId('archivo-fila')).toHaveTextContent('rut.pdf');
    expect(screen.getByTestId('archivo-descargar')).toBeInTheDocument();
    expect(screen.queryByTestId('btn-cargar-archivo')).not.toBeInTheDocument();
    expect(screen.queryByTestId('archivo-tipo')).not.toBeInTheDocument();
    expect(screen.queryByTestId('archivo-eliminar')).not.toBeInTheDocument();
  });
});
