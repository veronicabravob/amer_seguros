/** HU-004 — listado de aseguradoras conectado al API (CA-5, pestañas, paginación). */

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import AseguradorasListPage from './AseguradorasListPage';

function respuesta(estado: number, cuerpo: unknown) {
  return { ok: estado >= 200 && estado < 300, status: estado, json: async () => cuerpo } as Response;
}

function aseguradora(id: number, nombre: string, activa = true) {
  return {
    id,
    nombre,
    nit: `860.000.000-${id % 10}`,
    email: '',
    telefono: '',
    direccion: '',
    codigo_intermediario: '',
    cuenta_bancaria: '',
    link_pago: '',
    pct_iva: '19.00',
    pct_retencion: '0.00',
    pct_retencion_iva: '0.00',
    pct_retencion_ica: '0.00',
    activa,
    ramos: id,
    creado_en: '2026-11-10T10:00:00-05:00',
  };
}

function montar() {
  return render(
    <MemoryRouter initialEntries={['/configuracion/aseguradoras']}>
      <Routes>
        <Route path="/configuracion/aseguradoras" element={<AseguradorasListPage />} />
        <Route path="/configuracion/aseguradoras/nueva" element={<div>formulario</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn());
});

afterEach(() => {
  vi.unstubAllGlobals();
});

it('separa activas e inactivas con sus conteos', async () => {
  vi.mocked(fetch).mockResolvedValue(
    respuesta(200, [aseguradora(1, 'Allianz'), aseguradora(2, 'HDI', false)]),
  );
  montar();

  expect(await screen.findAllByTestId('aseguradora-fila')).toHaveLength(1);
  expect(screen.getByTestId('tab-activas')).toHaveTextContent('1');
  expect(screen.getByTestId('tab-inactivas')).toHaveTextContent('1');

  await userEvent.click(screen.getByTestId('tab-inactivas'));

  expect(screen.getByTestId('aseguradora-nombre')).toHaveTextContent('HDI');
});

it('CA-5 · la búsqueda se envía al API como q', async () => {
  vi.mocked(fetch).mockResolvedValue(respuesta(200, []));
  montar();
  await screen.findByTestId('aseguradoras-vacio');

  await userEvent.type(screen.getByTestId('aseguradora-buscador'), 'hd');

  await waitFor(() =>
    expect(vi.mocked(fetch).mock.calls.at(-1)?.[0]).toBe('/api/aseguradoras?q=hd'),
  );
  expect(screen.getByTestId('aseguradoras-vacio')).toHaveTextContent('Ninguna aseguradora coincide');
});

it('pagina de a 10 filas', async () => {
  const muchas = Array.from({ length: 12 }, (_, i) => aseguradora(i + 1, `Aseguradora ${i + 1}`));
  vi.mocked(fetch).mockResolvedValue(respuesta(200, muchas));
  montar();

  expect(await screen.findAllByTestId('aseguradora-fila')).toHaveLength(10);
  await userEvent.click(screen.getByRole('button', { name: 'Página siguiente' }));

  expect(screen.getAllByTestId('aseguradora-fila')).toHaveLength(2);
  expect(screen.getByText('Mostrando 2 de 12 aseguradoras')).toBeInTheDocument();
});

it('el botón de editar abre el formulario con el id', async () => {
  vi.mocked(fetch).mockResolvedValue(respuesta(200, [aseguradora(7, 'Mapfre')]));
  montar();

  await userEvent.click(await screen.findByRole('button', { name: 'Editar Mapfre' }));

  expect(screen.getByText('formulario')).toBeInTheDocument();
});

it('un error del API ofrece reintentar', async () => {
  vi.mocked(fetch)
    .mockResolvedValueOnce(respuesta(503, { codigo: 'x', mensaje: 'Servicio caído' }))
    .mockResolvedValueOnce(respuesta(200, [aseguradora(1, 'Allianz')]));
  montar();

  expect(await screen.findByTestId('aseguradoras-error')).toHaveTextContent('Servicio caído');
  await userEvent.click(screen.getByRole('button', { name: 'Reintentar' }));

  expect(await screen.findAllByTestId('aseguradora-fila')).toHaveLength(1);
});
