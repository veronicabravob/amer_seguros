/** HU-021 — indicadores del tablero conectados al API. */

import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as api from '../api/tablero';
import { ApiError } from '../api/client';
import { ConSesion } from '../test/sesion';
import { usuarioDePrueba } from '../test/usuario';
import DashboardPage from './DashboardPage';

vi.mock('../api/tablero', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../api/tablero')>()),
  obtenerKpis: vi.fn(),
}));

function kpis(extra: Partial<api.Kpis> = {}): api.Kpis {
  return {
    fecha_corte: '2026-11-27',
    fecha_comparacion: '2026-10-31',
    alcance: 'agencia',
    polizas_activas: { valor: 685, anterior: 657, variacion: 4.3 },
    prima_cartera: { valor: '4812000000.00', anterior: '4505000000.00', variacion: 6.8 },
    por_vencer: { valor: 23, anterior: 25, variacion: -8 },
    renovaciones_abiertas: { valor: 11, anterior: 11, variacion: 0, vencidas: 3 },
    ...extra,
  };
}

function montar() {
  return render(
    <ConSesion usuario={usuarioDePrueba('Administrador')}>
      <MemoryRouter>
        <DashboardPage />
      </MemoryRouter>
    </ConSesion>,
  );
}

const tarjeta = (clave: string) => screen.getByTestId(`kpi-${clave}`);

beforeEach(() => {
  vi.mocked(api.obtenerKpis).mockReset();
});

describe('HU-021 · indicadores del tablero', () => {
  it('CA-1 muestra los valores del API, no valores fijos', async () => {
    vi.mocked(api.obtenerKpis).mockResolvedValue(
      kpis({ polizas_activas: { valor: 1234, anterior: 0, variacion: null } }),
    );
    montar();

    expect(await screen.findByText('1.234')).toBeInTheDocument();
    expect(screen.getByTestId('kpi-por-vencer-valor')).toHaveTextContent('23');
    expect(screen.getByTestId('kpi-renovaciones-valor')).toHaveTextContent('11');
    expect(screen.queryByText('685')).not.toBeInTheDocument();
    expect(api.obtenerKpis).toHaveBeenCalledTimes(1);
  });

  it('muestra "…" mientras carga', () => {
    vi.mocked(api.obtenerKpis).mockReturnValue(new Promise(() => {}));
    montar();
    expect(screen.getByTestId('kpi-activas-valor')).toHaveTextContent('…');
    expect(screen.getByTestId('kpis')).toHaveAttribute('aria-busy', 'true');
  });

  it('CA-2 variación con signo y color: verde al alza, rojo a la baja, neutra sin cambio', async () => {
    vi.mocked(api.obtenerKpis).mockResolvedValue(kpis());
    montar();

    const alza = await screen.findByTestId('kpi-activas-variacion');
    expect(alza).toHaveTextContent('▲ 4,3% vs mes anterior');
    expect(alza).toHaveClass('up');
    const baja = screen.getByTestId('kpi-por-vencer-variacion');
    expect(baja).toHaveTextContent('▼ 8% vs mes anterior');
    expect(baja).toHaveClass('dn');
    const igual = screen.getByTestId('kpi-renovaciones-variacion');
    expect(igual).toHaveTextContent('= 0% vs mes anterior');
    expect(igual).not.toHaveClass('up');
    expect(igual).not.toHaveClass('dn');
  });

  it('CA-3 sin historia omite la variación en lugar de mostrar 0 %', async () => {
    vi.mocked(api.obtenerKpis).mockResolvedValue(
      kpis({
        polizas_activas: { valor: 2, anterior: 0, variacion: null },
        prima_cartera: { valor: '2380000.00', anterior: '0.00', variacion: null },
        por_vencer: { valor: 1, anterior: 0, variacion: null },
        renovaciones_abiertas: { valor: 2, anterior: 0, variacion: null, vencidas: 1 },
      }),
    );
    montar();

    await screen.findByText('$2,4M');
    expect(screen.queryByTestId('kpi-activas-variacion')).not.toBeInTheDocument();
    expect(screen.queryByTestId('kpi-prima-variacion')).not.toBeInTheDocument();
    expect(screen.queryByText(/0%/)).not.toBeInTheDocument();
    expect(within(tarjeta('por-vencer')).getByTestId('kpi-por-vencer-nota')).toHaveTextContent(
      'Requieren gestión',
    );
    expect(within(tarjeta('renovaciones')).getByTestId('kpi-renovaciones-nota')).toHaveTextContent(
      '1 vencida',
    );
  });

  it('CA-3 sin historia ni pendientes no muestra ninguna línea', async () => {
    vi.mocked(api.obtenerKpis).mockResolvedValue(
      kpis({
        por_vencer: { valor: 0, anterior: 0, variacion: null },
        renovaciones_abiertas: { valor: 0, anterior: 0, variacion: null, vencidas: 0 },
      }),
    );
    montar();
    await screen.findByTestId('kpi-activas-variacion');
    expect(screen.queryByTestId('kpi-por-vencer-nota')).not.toBeInTheDocument();
    expect(screen.queryByTestId('kpi-renovaciones-nota')).not.toBeInTheDocument();
  });

  it('CA-5 la prima se abrevia en millones con el valor exacto al pasar el cursor', async () => {
    vi.mocked(api.obtenerKpis).mockResolvedValue(kpis());
    montar();

    const valor = await screen.findByTestId('kpi-prima-valor');
    expect(valor).toHaveTextContent('$4.812M');
    expect(valor).toHaveAttribute('title', '$ 4.812.000.000');
    expect(screen.getByTestId('kpi-activas-valor')).not.toHaveAttribute('title');
  });

  it('un error muestra el aviso y "Reintentar" vuelve a consultar', async () => {
    vi.mocked(api.obtenerKpis)
      .mockRejectedValueOnce(
        new ApiError(500, { codigo: 'error_interno', mensaje: 'Ocurrió un error inesperado' }),
      )
      .mockResolvedValueOnce(kpis());
    montar();

    expect(await screen.findByTestId('kpis-error')).toHaveTextContent('Ocurrió un error inesperado');
    await userEvent.click(screen.getByRole('button', { name: 'Reintentar' }));
    expect(await screen.findByTestId('kpi-prima-valor')).toHaveTextContent('$4.812M');
  });
});
