/** HU-018 CA-4 — comisiones por vendedor y periodo. */

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as comisiones from '../../api/comisiones';
import * as vendedores from '../../api/vendedores';
import { VENDEDOR } from '../../test/vendedor';
import ComisionesPage from './ComisionesPage';

vi.mock('../../api/vendedores', async (original) => ({
  ...(await original<typeof import('../../api/vendedores')>()),
  listarVendedores: vi.fn(),
}));
vi.mock('../../api/comisiones', async (original) => ({
  ...(await original<typeof import('../../api/comisiones')>()),
  consultarPeriodo: vi.fn(),
}));

const CAMPOS = {
  base: 'agencia_sin_deducciones',
  base_texto: 'Comisión agencia sin deducciones',
  anio: 1,
  valor_base: '200000.00',
  pct_comision: '30.00',
  valor_comision: '60000.00',
  pct_retencion: '10.00',
  valor_retencion: '6000.00',
  pct_retencion_ica: '0.00',
  valor_retencion_ica: '0.00',
  pct_iva: '0.00',
  valor_iva: '0.00',
  neto: '54000.00',
  total_pagar: '54000.00',
};

const CONSULTA: comisiones.ConsultaPeriodo = {
  vendedor: { id: 7, nombre: 'Jair Suescún' },
  desde: '2026-11-01',
  hasta: '2026-11-27',
  polizas: [
    { ...CAMPOS, id: 1, numero: 'AUT-1', cliente: 'Cliente Uno', fecha_expedicion: '2026-11-05', estado: 'Vigente', renovacion: false, comision_agencia: '200000.00' },
    { ...CAMPOS, id: 2, numero: 'AUT-2', cliente: 'Cliente Dos', fecha_expedicion: null, estado: 'Vigente', renovacion: true, comision_agencia: '200000.00' },
  ],
  cantidad: 2,
  totales: {
    valor_comision: '120000.00',
    valor_retencion: '12000.00',
    valor_retencion_ica: '0.00',
    valor_iva: '0.00',
    neto: '108000.00',
    total_pagar: '108000.00',
  },
};

function montar() {
  return render(
    <MemoryRouter>
      <ComisionesPage />
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.mocked(vendedores.listarVendedores)
    .mockReset()
    .mockResolvedValue({ resultados: [VENDEDOR, { ...VENDEDOR, id: 8, nombre: 'Ex', activo: false }], conteos: { activos: 1, inactivos: 1 } });
  vi.mocked(comisiones.consultarPeriodo).mockReset().mockResolvedValue(CONSULTA);
});

describe('ComisionesPage', () => {
  it('HU-018 CA-4 · lista las pólizas del periodo con su total', async () => {
    montar();

    const filas = await screen.findAllByTestId('comision-fila');
    expect(filas).toHaveLength(2);
    expect(filas[1]).toHaveTextContent('RENOV');
    expect(screen.getAllByTestId('comision-bruta')[0]).toHaveTextContent('$ 60.000');
    expect(screen.getByTestId('comisiones-total')).toHaveTextContent('2 pólizas');
    expect(screen.getByTestId('comisiones-total-bruta')).toHaveTextContent('$ 120.000');
    expect(screen.getByTestId('comisiones-total-neto')).toHaveTextContent('$ 108.000');
    expect(screen.getByRole('option', { name: 'Ex (inactivo)' })).toBeInTheDocument();
    expect(comisiones.consultarPeriodo).toHaveBeenLastCalledWith(
      expect.objectContaining({ vendedor: 7 }),
      expect.anything(),
    );
  });

  it('cambia de vendedor y de rango', async () => {
    montar();
    await screen.findAllByTestId('comision-fila');

    await userEvent.selectOptions(screen.getByTestId('comisiones-vendedor'), '8');
    await userEvent.clear(screen.getByTestId('comisiones-desde'));
    await userEvent.type(screen.getByTestId('comisiones-desde'), '2026-01-01');

    await waitFor(() =>
      expect(comisiones.consultarPeriodo).toHaveBeenLastCalledWith(
        expect.objectContaining({ vendedor: 8, desde: '2026-01-01' }),
        expect.anything(),
      ),
    );
  });

  it('periodo sin pólizas', async () => {
    vi.mocked(comisiones.consultarPeriodo).mockResolvedValue({ ...CONSULTA, polizas: [], cantidad: 1 });
    montar();

    expect(await screen.findByTestId('comisiones-vacio')).toHaveTextContent('no tiene pólizas expedidas');
  });

  it('un rango invertido muestra el mensaje del API sin reintentar', async () => {
    vi.mocked(comisiones.consultarPeriodo).mockRejectedValue(
      new ApiError(422, { mensaje: 'La fecha inicial no puede ser posterior a la final', campo: 'desde' }),
    );
    montar();

    expect(await screen.findByTestId('comisiones-error')).toHaveTextContent('posterior a la final');
    expect(screen.queryByRole('button', { name: 'Reintentar' })).toBeNull();
  });

  it('otro error ofrece reintentar', async () => {
    vi.mocked(comisiones.consultarPeriodo).mockRejectedValueOnce(new ApiError(500, { mensaje: 'Falla' }));
    montar();

    await userEvent.click(await screen.findByRole('button', { name: 'Reintentar' }));
    expect(await screen.findAllByTestId('comision-fila')).toHaveLength(2);
  });

  it('sin vendedores', async () => {
    vi.mocked(vendedores.listarVendedores).mockResolvedValue({ resultados: [], conteos: { activos: 0, inactivos: 0 } });
    montar();

    expect(await screen.findByText('No hay vendedores registrados')).toBeInTheDocument();
  });

  it('periodo del mes y llamadas', async () => {
    expect(comisiones.periodoDelMes(new Date(2026, 1, 9))).toEqual({ desde: '2026-02-01', hasta: '2026-02-09' });
    const real = await vi.importActual<typeof import('../../api/comisiones')>('../../api/comisiones');
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => ({}) } as Response);
    vi.stubGlobal('fetch', fetchMock);
    await real.consultarPeriodo({ vendedor: 7, desde: '2026-11-01', hasta: '2026-11-27' });
    await real.comisionDePoliza(5);
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
      '/api/comisiones?vendedor=7&desde=2026-11-01&hasta=2026-11-27',
      '/api/polizas/5/comision',
    ]);
    vi.unstubAllGlobals();
  });
});
