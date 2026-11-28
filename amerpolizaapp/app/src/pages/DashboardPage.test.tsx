/** HU-021, HU-022 y HU-023 — el tablero conectado al API. */

import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as api from '../api/tablero';
import { ApiError } from '../api/client';
import { ConSesion } from '../test/sesion';
import { usuarioDePrueba } from '../test/usuario';
import DashboardPage from './DashboardPage';

vi.mock('../api/tablero', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../api/tablero')>()),
  obtenerKpis: vi.fn(),
  obtenerAtencion: vi.fn(),
  obtenerProduccion: vi.fn(),
  obtenerCarteraRamo: vi.fn(),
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

function Ruta() {
  const { pathname, search } = useLocation();
  return <div data-testid="ruta">{pathname + search}</div>;
}

function montar() {
  return render(
    <ConSesion usuario={usuarioDePrueba('Administrador')}>
      <MemoryRouter initialEntries={['/dashboard']}>
        <Routes>
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="*" element={<Ruta />} />
        </Routes>
      </MemoryRouter>
    </ConSesion>,
  );
}

const tarjeta = (clave: string) => screen.getByTestId(`kpi-${clave}`);

beforeEach(() => {
  vi.mocked(api.obtenerKpis).mockReset();
  vi.mocked(api.obtenerAtencion).mockReset();
  vi.mocked(api.obtenerKpis).mockResolvedValue(kpis());
  vi.mocked(api.obtenerAtencion).mockResolvedValue(bandeja([]));
  vi.mocked(api.obtenerProduccion).mockReset();
  vi.mocked(api.obtenerCarteraRamo).mockReset();
  vi.mocked(api.obtenerProduccion).mockResolvedValue(produccion());
  vi.mocked(api.obtenerCarteraRamo).mockResolvedValue(CARTERA);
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

function elemento(extra: Partial<api.ElementoAtencion> = {}): api.ElementoAtencion {
  return {
    poliza_id: 7,
    numero: 'AUT-4451-08',
    cliente_id: 3,
    cliente: 'Alberto Guzmán Latorre',
    ramo: 'Autos/Vehículos · Vehículos livianos',
    tipo: 'vencida',
    etiqueta_tipo: 'Vencida',
    color: 'red',
    dias_restantes: -26,
    detalle: 'AUT-4451-08 · Autos/Vehículos · vencida hace 26 días',
    accion: 'renovar',
    etiqueta_accion: 'Renovar',
    ...extra,
  };
}

function bandeja(elementos: api.ElementoAtencion[], extra: Partial<api.Atencion> = {}): api.Atencion {
  return {
    total: elementos.length,
    por_tipo: { vencida: 0, por_vencer: 0, renovacion: 0, cobro: 0 },
    ver_todo: elementos.length ? 'vencida' : null,
    elementos,
    ...extra,
  };
}

describe('HU-022 · bandeja "Requiere tu atención"', () => {
  it('CA-1 lista los elementos en el orden del API con cliente, detalle, tipo y acción', async () => {
    vi.mocked(api.obtenerAtencion).mockResolvedValue(
      bandeja([
        elemento(),
        elemento({
          poliza_id: 8,
          numero: '100-0575-31',
          cliente: 'Estructuras Livianas SAS',
          tipo: 'por_vencer',
          etiqueta_tipo: 'Por vencer',
          color: 'amb',
          detalle: '100-0575-31 · Cumplimiento · vence en 12 días',
          accion: 'contactar',
          etiqueta_accion: 'Contactar',
        }),
      ]),
    );
    montar();

    const filas = await screen.findAllByTestId('atencion-fila');
    expect(filas).toHaveLength(2);
    expect(filas[0]).toHaveTextContent('Alberto Guzmán Latorre');
    expect(filas[0]).toHaveTextContent('vencida hace 26 días');
    expect(within(filas[0]).getByTestId('atencion-tipo')).toHaveTextContent('Vencida');
    expect(within(filas[1]).getByTestId('atencion-accion')).toHaveTextContent('Contactar');
    expect(screen.queryByText('Distribuidora El Roble SAS')).not.toBeInTheDocument();
  });

  it('CA-2 semáforo: rojo vencida, ámbar por vencer, verde azulado renovación', async () => {
    vi.mocked(api.obtenerAtencion).mockResolvedValue(
      bandeja([
        elemento(),
        elemento({ poliza_id: 8, tipo: 'por_vencer', color: 'amb', etiqueta_tipo: 'Por vencer' }),
        elemento({ poliza_id: 9, tipo: 'renovacion', color: 'teal', etiqueta_tipo: 'Renovación' }),
      ]),
    );
    montar();

    const tipos = await screen.findAllByTestId('atencion-tipo');
    expect(tipos.map((t) => t.className)).toEqual(['att-type red', 'att-type amb', 'att-type teal']);
  });

  it('CA-3 "Renovar" abre la renovación; "Contactar" el cliente; "Gestionar" la póliza', async () => {
    expect(api.destinoDeAccion(elemento())).toBe('/polizas/7/renovar');
    expect(api.destinoDeAccion(elemento({ accion: 'contactar' }))).toBe('/clientes/3');
    expect(api.destinoDeAccion(elemento({ accion: 'gestionar' }))).toBe('/polizas/7');
    expect(api.destinoDeAccion(elemento({ accion: 'recordar' }))).toBe('/polizas/7?tab=cobros');

    vi.mocked(api.obtenerAtencion).mockResolvedValue(bandeja([elemento()]));
    montar();
    await userEvent.click(await screen.findByRole('button', { name: 'Renovar' }));
    expect(screen.getByTestId('ruta')).toHaveTextContent('/polizas/7/renovar');
  });

  it('HU-029 CA-5 la fila de cobro en ámbar con su saldo y "Recordar" abre la bitácora de cobro', async () => {
    const cobro = elemento({
      poliza_id: 12,
      numero: 'HOG-0091-22',
      cliente: 'Marta Lucía Pineda',
      tipo: 'cobro',
      etiqueta_tipo: 'Cobro',
      color: 'amb',
      detalle: 'HOG-0091-22 · Hogar · saldo $ 1.000.000',
      accion: 'recordar',
      etiqueta_accion: 'Recordar',
    });
    vi.mocked(api.obtenerAtencion).mockResolvedValue(
      bandeja([elemento(), cobro], { por_tipo: { vencida: 1, por_vencer: 0, renovacion: 0, cobro: 1 } }),
    );
    montar();

    const filas = await screen.findAllByTestId('atencion-fila');
    expect(filas[1]).toHaveAttribute('data-tipo', 'cobro');
    expect(filas[1]).toHaveTextContent('Marta Lucía Pineda');
    expect(filas[1]).toHaveTextContent('saldo $ 1.000.000');
    expect(within(filas[1]).getByTestId('atencion-tipo')).toHaveTextContent('Cobro');
    expect(within(filas[1]).getByTestId('atencion-tipo')).toHaveClass('amb');
    await userEvent.click(within(filas[1]).getByRole('button', { name: 'Recordar' }));
    expect(screen.getByTestId('ruta')).toHaveTextContent('/polizas/12?tab=cobros');
  });

  it('CA-4 sin pendientes muestra "No tienes pendientes por ahora"', async () => {
    vi.mocked(api.obtenerAtencion).mockResolvedValue(bandeja([]));
    montar();
    expect(await screen.findByTestId('atencion-vacia')).toHaveTextContent('No tienes pendientes por ahora');
    expect(screen.queryAllByTestId('atencion-fila')).toHaveLength(0);
    expect(screen.getByTestId('atencion-ver-todo')).toHaveAttribute('href', '/polizas');
  });

  it('CA-6 "Ver todo" lleva al listado con el chip que indica el API', async () => {
    vi.mocked(api.obtenerAtencion).mockResolvedValue(bandeja([elemento()], { ver_todo: 'por_vencer' }));
    montar();
    await screen.findAllByTestId('atencion-fila');
    expect(screen.getByTestId('atencion-ver-todo')).toHaveAttribute('href', '/polizas?estado=por_vencer');
  });

  it('un error muestra el aviso y "Reintentar"', async () => {
    vi.mocked(api.obtenerAtencion)
      .mockRejectedValueOnce(new ApiError(500, { codigo: 'error_interno', mensaje: 'Falló la bandeja' }))
      .mockResolvedValueOnce(bandeja([elemento()]));
    montar();
    const aviso = await screen.findByTestId('atencion-error');
    expect(aviso).toHaveTextContent('Falló la bandeja');
    await userEvent.click(within(aviso).getByRole('button', { name: 'Reintentar' }));
    expect(await screen.findAllByTestId('atencion-fila')).toHaveLength(1);
  });
});

function mes(m: string, etiqueta: string, nuevas: number, actual = false): api.MesProduccion {
  return { mes: m, etiqueta, nuevas, renovaciones: 0, prima: '0.00', actual };
}

function produccion(extra: Partial<api.Produccion> = {}): api.Produccion {
  return {
    serie: [
      mes('2026-06', 'Jun', 9),
      mes('2026-07', 'Jul', 12),
      mes('2026-08', 'Ago', 0),
      mes('2026-09', 'Sep', 14),
      mes('2026-10', 'Oct', 16),
      mes('2026-11', 'Nov', 4, true),
    ],
    mes_actual: 4,
    variacion: -75,
    ...extra,
  };
}

const CARTERA: api.RamoCartera[] = [
  { ramo: 'Cumplimiento', polizas: 4, prima: '77100000.00', comision: '11565000.00', porcentaje: 100 },
  { ramo: 'Autos/Vehículos', polizas: 1, prima: '42800000.00', comision: '6420000.00', porcentaje: 56 },
];

describe('HU-023 · producción mensual', () => {
  it('CA-1 seis columnas con el mes en curso resaltado y su total arriba', async () => {
    montar();
    const columnas = await screen.findAllByRole('img', { name: /pólizas? nuevas?/ });
    expect(columnas).toHaveLength(6);
    expect(screen.getByTestId('prod-mes-2026-11')).toHaveClass('on');
    expect(screen.getByTestId('prod-mes-2026-10')).not.toHaveClass('on');
    expect(screen.getByTestId('produccion-mes-actual')).toHaveTextContent('4');
    expect(screen.getByTestId('produccion-variacion')).toHaveTextContent('▼ 75%');
  });

  it('CA-4 un mes sin producción queda en cero sin romper la escala', async () => {
    montar();
    const agosto = await screen.findByTestId('prod-mes-2026-08');
    const barra = (testid: string) => screen.getByTestId(testid).querySelector('.prodbar') as HTMLElement;
    expect(barra('prod-mes-2026-08').style.height).toBe('0%');
    expect(agosto).toHaveAttribute('data-valor', '0');
    expect(barra('prod-mes-2026-10').style.height).toBe('100%');
    expect(barra('prod-mes-2026-06').style.height).toBe('56%');
  });

  it('CA-4 sin producción en ningún mes todas las columnas quedan en cero', async () => {
    vi.mocked(api.obtenerProduccion).mockResolvedValue(
      produccion({
        serie: produccion().serie.map((m) => ({ ...m, nuevas: 0 })),
        mes_actual: 0,
        variacion: null,
      }),
    );
    montar();
    await screen.findByTestId('prod-mes-2026-08');
    for (const col of screen.getAllByRole('img', { name: /pólizas nuevas/ })) {
      expect((col.querySelector('.prodbar') as HTMLElement).style.height).toBe('0%');
    }
    expect(screen.queryByTestId('produccion-variacion')).not.toBeInTheDocument();
  });

  it('CA-5 cada barra expone su valor como texto accesible', async () => {
    montar();
    expect(await screen.findByRole('img', { name: 'Nov 2026: 4 pólizas nuevas' })).toBeInTheDocument();
    expect(screen.getByRole('img', { name: 'Ago 2026: 0 pólizas nuevas' })).toBeInTheDocument();
  });

  it('el gráfico consulta seis meses', async () => {
    montar();
    await screen.findByTestId('prod-mes-2026-11');
    expect(api.obtenerProduccion).toHaveBeenCalledWith(6, expect.anything());
  });
});

describe('HU-023 · cartera por ramo', () => {
  it('CA-2 ramos en el orden del API con pólizas, prima y comisión', async () => {
    montar();
    const filas = await screen.findAllByTestId('ramo-fila');
    expect(filas).toHaveLength(2);
    expect(within(filas[0]).getByTestId('ramo-nombre')).toHaveTextContent('Cumplimiento');
    expect(within(filas[0]).getByTestId('ramo-valores')).toHaveTextContent(
      '4 pólizas · $ 77.100.000 · comisión $ 11.565.000',
    );
    expect(within(filas[1]).getByTestId('ramo-valores')).toHaveTextContent('1 póliza · $ 42.800.000');
  });

  it('CA-3 la barra usa el porcentaje frente al ramo de mayor prima', async () => {
    montar();
    const barras = await screen.findAllByTestId('ramo-barra');
    expect(barras.map((b) => b.style.width)).toEqual(['100%', '56%']);
  });

  it('sin comisión (perfil sin permiso) no muestra el texto de comisión', async () => {
    vi.mocked(api.obtenerCarteraRamo).mockResolvedValue(CARTERA.map((r) => ({ ...r, comision: null })));
    montar();
    await screen.findAllByTestId('ramo-fila');
    expect(screen.getByTestId('cartera-ramo')).not.toHaveTextContent('comisión');
  });

  it('sin pólizas vigentes muestra el estado vacío', async () => {
    vi.mocked(api.obtenerCarteraRamo).mockResolvedValue([]);
    montar();
    expect(await screen.findByTestId('cartera-ramo-vacia')).toHaveTextContent('Sin pólizas vigentes');
  });
});

describe('HU-023 · errores', () => {
  it('un fallo de la producción o de la cartera muestra el aviso con "Reintentar"', async () => {
    vi.mocked(api.obtenerProduccion).mockRejectedValueOnce(
      new ApiError(500, { codigo: 'error_interno', mensaje: 'Sin serie' }),
    );
    vi.mocked(api.obtenerCarteraRamo)
      .mockRejectedValueOnce(new ApiError(500, { codigo: 'error_interno', mensaje: 'Sin cartera' }))
      .mockResolvedValueOnce(CARTERA);
    montar();
    expect(await screen.findByTestId('produccion-error')).toHaveTextContent('Sin serie');
    const aviso = await screen.findByTestId('cartera-ramo-error');
    expect(aviso).toHaveTextContent('Sin cartera');
    await userEvent.click(within(aviso).getByRole('button', { name: 'Reintentar' }));
    expect(await screen.findAllByTestId('ramo-fila')).toHaveLength(2);
  });
});
