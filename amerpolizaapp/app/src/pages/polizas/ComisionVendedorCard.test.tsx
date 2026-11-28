/** HU-018 CA-1, CA-2, CA-3 — tarjeta "Comisión del vendedor" del detalle. */

import { render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as api from '../../api/comisiones';
import ComisionVendedorCard from './ComisionVendedorCard';

vi.mock('../../api/comisiones', async (original) => ({
  ...(await original<typeof import('../../api/comisiones')>()),
  comisionDePoliza: vi.fn(),
}));

const CON_VENDEDOR: api.ComisionPoliza = {
  poliza_id: 5,
  numero: 'AUT-1',
  agencia: { pct_comision: '20.00', valor_comision: '200000.00', retenciones: '22000.00', comision_neta: '178000.00' },
  vendedor: { id: 7, nombre: 'Carlos Rincón', es_agencia: false },
  sin_vendedor: false,
  excede_agencia: false,
  base: 'agencia_sin_deducciones',
  base_texto: 'Comisión agencia sin deducciones',
  anio: 2,
  valor_base: '200000.00',
  pct_comision: '30.00',
  valor_comision: '60000.00',
  pct_retencion: '10.00',
  valor_retencion: '6000.00',
  pct_retencion_ica: '0.97',
  valor_retencion_ica: '582.00',
  pct_iva: '0.00',
  valor_iva: '0.00',
  neto: '53418.00',
  total_pagar: '53418.00',
};

beforeEach(() => {
  vi.mocked(api.comisionDePoliza).mockReset().mockResolvedValue(CON_VENDEDOR);
});

describe('ComisionVendedorCard', () => {
  it('HU-018 CA-1 / CA-2 · agencia, base, bruta, retenciones y neto', async () => {
    render(<ComisionVendedorCard polizaId={5} />);

    expect(await screen.findByTestId('comision-agencia')).toHaveTextContent('Comisión agencia (20%)$ 200.000');
    expect(screen.getByTestId('comision-vendedor-nombre')).toHaveTextContent('Carlos Rincón');
    expect(screen.getByTestId('comision-vendedor-base')).toHaveTextContent('Comisión agencia sin deducciones');
    expect(screen.getByTestId('comision-vendedor-bruta')).toHaveTextContent('Comisión bruta (30% · año 2)$ 60.000');
    expect(screen.getByTestId('comision-vendedor-retencion')).toHaveTextContent('$ 6.000');
    expect(screen.getByTestId('comision-vendedor-ica')).toHaveTextContent('$ 582');
    expect(screen.getByTestId('comision-vendedor-neto')).toHaveTextContent('$ 53.418');
    expect(screen.queryByTestId('comision-vendedor-iva')).toBeNull();
    expect(screen.queryByTestId('comision-excede')).toBeNull();
  });

  it('agencia que factura IVA y aviso de exceso', async () => {
    vi.mocked(api.comisionDePoliza).mockResolvedValue({
      ...CON_VENDEDOR,
      anio: 1,
      pct_iva: '19.00',
      valor_iva: '11400.00',
      total_pagar: '64818.00',
      excede_agencia: true,
    });
    render(<ComisionVendedorCard polizaId={5} />);

    expect(await screen.findByTestId('comision-vendedor-iva')).toHaveTextContent('$ 11.400');
    expect(screen.getByTestId('comision-vendedor-bruta')).toHaveTextContent('Comisión bruta (30%)');
    expect(screen.getByTestId('comision-vendedor-total')).toHaveTextContent('$ 64.818');
    expect(screen.getByTestId('comision-excede')).toBeInTheDocument();
  });

  it('HU-018 CA-3 · sin vendedor lo dice y muestra $ 0', async () => {
    vi.mocked(api.comisionDePoliza).mockResolvedValue({ ...CON_VENDEDOR, vendedor: null, sin_vendedor: true });
    render(<ComisionVendedorCard polizaId={5} />);

    expect(await screen.findByTestId('comision-vendedor-nombre')).toHaveTextContent('Sin vendedor asignado');
    expect(screen.getByTestId('comision-vendedor-bruta')).toHaveTextContent('$ 0');
  });

  it('error', async () => {
    vi.mocked(api.comisionDePoliza).mockRejectedValue(new ApiError(500, { mensaje: 'Falla' }));
    render(<ComisionVendedorCard polizaId={5} />);

    expect(await screen.findByText('Falla')).toBeInTheDocument();
  });
});
