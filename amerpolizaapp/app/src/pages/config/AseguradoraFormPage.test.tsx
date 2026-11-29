/** HU-004 — formulario de aseguradora (CA-2, CA-3, CA-4, CA-6, edición). */

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import AseguradoraFormPage from './AseguradoraFormPage';

function respuesta(estado: number, cuerpo: unknown) {
  return { ok: estado >= 200 && estado < 300, status: estado, json: async () => cuerpo } as Response;
}

const EXISTENTE = {
  id: 4,
  nombre: 'HDI Seguros',
  nit: '860.004.875-6',
  email: 'contacto@hdi.com.co',
  telefono: '+57 601 307 7050',
  direccion: '',
  codigo_intermediario: '',
  cuenta_bancaria: '',
  link_pago: '',
  pct_iva: '19.00',
  pct_retencion: '0.00',
  pct_retencion_iva: '0.00',
  pct_retencion_ica: '0.00',
  activa: true,
  gira_neto: false,
  ramos: 0,
  creado_en: '2026-11-10T10:00:00-05:00',
};

function montar(ruta = '/configuracion/aseguradoras/nueva') {
  return render(
    <MemoryRouter initialEntries={[ruta]}>
      <Routes>
        <Route path="/configuracion/aseguradoras/nueva" element={<AseguradoraFormPage />} />
        <Route path="/configuracion/aseguradoras" element={<div>listado</div>} />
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

describe('alta', () => {
  it('CA-3 · sin nombre ni NIT marca los obligatorios y no llama al API', async () => {
    montar();

    await userEvent.click(screen.getByTestId('btn-guardar-aseguradora'));

    expect(screen.getByTestId('error-nombre')).toHaveTextContent('Este campo es obligatorio');
    expect(screen.getByTestId('error-nit')).toHaveTextContent('Este campo es obligatorio');
    expect(fetch).not.toHaveBeenCalled();
  });

  it('CA-3 · escribir en el campo quita su error', async () => {
    montar();
    await userEvent.click(screen.getByTestId('btn-guardar-aseguradora'));

    await userEvent.type(screen.getByTestId('campo-nombre'), 'X');

    expect(screen.queryByTestId('error-nombre')).not.toBeInTheDocument();
    expect(screen.getByTestId('error-nit')).toBeInTheDocument();
  });

  it('CA-1 · envía el alta y vuelve al listado', async () => {
    vi.mocked(fetch).mockResolvedValue(respuesta(201, EXISTENTE));
    montar();

    await userEvent.type(screen.getByTestId('campo-nombre'), 'Nueva');
    await userEvent.type(screen.getByTestId('campo-nit'), '9001234568');
    await userEvent.clear(screen.getByTestId('campo-pct_retencion'));
    await userEvent.type(screen.getByTestId('campo-pct_retencion'), '2,5');
    await userEvent.click(screen.getByTestId('btn-guardar-aseguradora'));

    expect(await screen.findByText('listado')).toBeInTheDocument();
    const [url, opciones] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe('/api/aseguradoras');
    expect(JSON.parse(opciones!.body as string)).toMatchObject({
      nombre: 'Nueva',
      nit: '9001234568',
      pct_retencion: '2.5',
    });
  });

  it('CA-2 · el 409 del NIT duplicado se pinta en el campo NIT', async () => {
    vi.mocked(fetch).mockResolvedValue(
      respuesta(409, {
        codigo: 'nit_duplicado',
        mensaje: 'Ya existe una aseguradora con este NIT',
        campo: 'nit',
      }),
    );
    montar();

    await userEvent.type(screen.getByTestId('campo-nombre'), 'Nueva');
    await userEvent.type(screen.getByTestId('campo-nit'), '860.004.875-6');
    await userEvent.click(screen.getByTestId('btn-guardar-aseguradora'));

    expect(await screen.findByTestId('error-nit')).toHaveTextContent(
      'Ya existe una aseguradora con este NIT',
    );
    expect(screen.getByTestId('campo-nit')).toHaveAttribute('aria-invalid', 'true');
  });

  it('un error sin campo (403) se muestra arriba', async () => {
    vi.mocked(fetch).mockResolvedValue(
      respuesta(403, { codigo: 'sin_permiso', mensaje: 'Tu rol no tiene permiso' }),
    );
    montar();

    await userEvent.type(screen.getByTestId('campo-nombre'), 'Nueva');
    await userEvent.type(screen.getByTestId('campo-nit'), '9001234568');
    await userEvent.click(screen.getByTestId('btn-guardar-aseguradora'));

    expect(await screen.findByTestId('aseguradora-error')).toHaveTextContent(
      'Tu rol no tiene permiso',
    );
  });
});

describe('edición', () => {
  it('precarga los datos y guarda con PUT', async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(respuesta(200, EXISTENTE))
      .mockResolvedValueOnce(respuesta(200, EXISTENTE));
    montar('/configuracion/aseguradoras/nueva?id=4');

    await waitFor(() => expect(screen.getByTestId('campo-nombre')).toHaveValue('HDI Seguros'));
    expect(screen.getByText('Editar aseguradora')).toBeInTheDocument();
    await userEvent.click(screen.getByTestId('btn-guardar-aseguradora'));

    await screen.findByText('listado');
    expect(vi.mocked(fetch).mock.calls[1][0]).toBe('/api/aseguradoras/4');
    expect(vi.mocked(fetch).mock.calls[1][1]).toMatchObject({ method: 'PUT' });
  });

  it('HU-035 · precarga «Gira neto de comisión» y la envía al guardar', async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(respuesta(200, { ...EXISTENTE, gira_neto: true }))
      .mockResolvedValueOnce(respuesta(200, EXISTENTE));
    montar('/configuracion/aseguradoras/nueva?id=4');

    const interruptor = await screen.findByTestId('switch-gira-neto');
    await waitFor(() => expect(interruptor).toHaveAttribute('aria-checked', 'true'));
    await userEvent.click(interruptor);
    expect(interruptor).toHaveAttribute('aria-checked', 'false');
    await userEvent.click(screen.getByTestId('btn-guardar-aseguradora'));

    await screen.findByText('listado');
    expect(JSON.parse(vi.mocked(fetch).mock.calls[1][1]!.body as string)).toMatchObject({ gira_neto: false });
  });

  it('CA-6 · muestra el mensaje cuando el API impide inactivar', async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(respuesta(200, EXISTENTE))
      .mockResolvedValueOnce(
        respuesta(409, {
          codigo: 'aseguradora_con_polizas_vigentes',
          mensaje: 'No se puede inactivar la aseguradora: 3 pólizas vigentes la referencian',
          campo: 'activa',
        }),
      );
    montar('/configuracion/aseguradoras/nueva?id=4');
    await waitFor(() => expect(screen.getByTestId('campo-nombre')).toHaveValue('HDI Seguros'));

    await userEvent.click(screen.getByTestId('btn-estado-aseguradora'));

    expect(await screen.findByTestId('aseguradora-error')).toHaveTextContent(
      '3 pólizas vigentes',
    );
    expect(screen.getByTestId('btn-estado-aseguradora')).toHaveTextContent('Inactivar');
  });

  it('inactiva y el botón pasa a "Activar"', async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(respuesta(200, EXISTENTE))
      .mockResolvedValueOnce(respuesta(200, { ...EXISTENTE, activa: false }));
    montar('/configuracion/aseguradoras/nueva?id=4');
    await waitFor(() => expect(screen.getByTestId('campo-nombre')).toHaveValue('HDI Seguros'));

    await userEvent.click(screen.getByTestId('btn-estado-aseguradora'));

    await waitFor(() =>
      expect(screen.getByTestId('btn-estado-aseguradora')).toHaveTextContent('Activar'),
    );
    expect(vi.mocked(fetch).mock.calls[1][0]).toBe('/api/aseguradoras/4/estado');
  });

  it('una aseguradora inexistente muestra el error', async () => {
    vi.mocked(fetch).mockResolvedValue(
      respuesta(404, { codigo: 'no_encontrado', mensaje: 'El recurso solicitado no existe' }),
    );
    montar('/configuracion/aseguradoras/nueva?id=999');

    expect(await screen.findByTestId('aseguradora-error')).toHaveTextContent(
      'El recurso solicitado no existe',
    );
  });
});
