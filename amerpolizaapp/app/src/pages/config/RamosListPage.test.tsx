/** HU-005 — listado de ramos conectado al API (CA-2 "+N", CA-4 marca, CA-5 búsqueda). */

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import RamosListPage from './RamosListPage';

function respuesta(estado: number, cuerpo: unknown) {
  return { ok: estado >= 200 && estado < 300, status: estado, json: async () => cuerpo } as Response;
}

function ramo(id: number, subramo: string, extra: Record<string, unknown> = {}) {
  return {
    id,
    ramo_principal: 'Autos/Vehículos',
    subramo,
    calcular_iva_gastos: false,
    aplica_iva: true,
    mostrar_mapa_oportunidad: true,
    activo: true,
    creado_en: '2026-01-02T10:00:00-05:00',
    comisiones: [],
    aseguradora_principal: null,
    adicionales: 0,
    ...extra,
  };
}

function montar() {
  return render(
    <MemoryRouter initialEntries={['/configuracion/ramos']}>
      <Routes>
        <Route path="/configuracion/ramos" element={<RamosListPage />} />
        <Route path="/configuracion/ramos/nuevo" element={<div>formulario</div>} />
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

it('muestra aseguradora principal, "+N", marca de IVA y fecha', async () => {
  vi.mocked(fetch).mockResolvedValue(
    respuesta(200, [
      ramo(1, 'Livianos', {
        aseguradora_principal: 'AXA Colpatria Seguros',
        adicionales: 1,
        calcular_iva_gastos: true,
      }),
      ramo(2, 'Pesados'),
      ramo(3, 'Viejo', { activo: false }),
    ]),
  );
  montar();

  const filas = await screen.findAllByTestId('ramo-fila');
  expect(filas).toHaveLength(2);
  expect(screen.getAllByTestId('ramo-aseguradora')[0]).toHaveTextContent('AXA Colpatria Seguros');
  expect(screen.getByTestId('ramo-mas')).toHaveTextContent('+1');
  expect(screen.getAllByTestId('ramo-aseguradora')[1]).toHaveTextContent('Sin aseguradoras');
  expect(screen.getAllByTestId('ramo-iva')[0]).toHaveClass('ag-yes');
  expect(screen.getAllByTestId('ramo-iva')[1]).toHaveClass('ag-no');
  expect(screen.getAllByTestId('ramo-fecha')[0]).toHaveTextContent('02 Ene 2026');
  expect(screen.getByTestId('tab-inactivos')).toHaveTextContent('1');

  await userEvent.click(screen.getByTestId('tab-inactivos'));
  expect(screen.getByTestId('ramo-nombre')).toHaveTextContent('Viejo');
});

it('CA-5 · la búsqueda se envía al API', async () => {
  vi.mocked(fetch).mockResolvedValue(respuesta(200, []));
  montar();
  await screen.findByTestId('ramos-vacio');

  await userEvent.type(screen.getByTestId('ramo-buscador'), 'hdi');

  await waitFor(() => expect(vi.mocked(fetch).mock.calls.at(-1)?.[0]).toBe('/api/ramos?q=hdi'));
  expect(screen.getByTestId('ramos-vacio')).toHaveTextContent('Ningún ramo coincide');
});

it('pagina, edita y reintenta', async () => {
  const muchos = Array.from({ length: 11 }, (_, i) => ramo(i + 1, `Ramo ${i + 1}`));
  vi.mocked(fetch)
    .mockResolvedValueOnce(respuesta(500, { codigo: 'x', mensaje: 'Falla' }))
    .mockResolvedValue(respuesta(200, muchos));
  montar();

  await userEvent.click(await screen.findByRole('button', { name: 'Reintentar' }));
  expect(await screen.findAllByTestId('ramo-fila')).toHaveLength(10);
  await userEvent.click(screen.getByRole('button', { name: 'Página siguiente' }));
  expect(screen.getAllByTestId('ramo-fila')).toHaveLength(1);
  await userEvent.click(screen.getByRole('button', { name: 'Página anterior' }));
  await userEvent.click(screen.getByRole('button', { name: 'Editar Ramo 1' }));

  expect(screen.getByText('formulario')).toBeInTheDocument();
});
