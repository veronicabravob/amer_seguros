/** HU-033 — Cobros → Por cobrar: listado de cuotas con saldo, filtros en la URL y totales. */

import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as api from '../../api/cobros';
import { ConSesion } from '../../test/sesion';
import { usuarioDePrueba } from '../../test/usuario';
import PorCobrarPage from './PorCobrarPage';
import { elegirEnFiltro } from '../../test/filtros';

vi.mock('../../api/cobros', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/cobros')>()),
  listarPorCobrar: vi.fn(),
}));

function cuota(id: number, extra: Partial<api.CuotaPorCobrar> = {}): api.CuotaPorCobrar {
  return {
    id,
    numero: 2,
    total_cuotas: 12,
    etiqueta: '2/12',
    poliza_id: 70 + id,
    poliza_numero: `POL-${id}`,
    ramo: 'Autos/Vehículos · Livianos',
    cliente_id: 5,
    cliente: 'Constructora Andina SAS',
    documento: '900.123.456-7',
    aseguradora_id: 1,
    aseguradora: 'Aseguradora Uno',
    vendedor: 'Ana Vendedora',
    fecha_vencimiento: '2026-06-05',
    valor: '100000.00',
    pagado: '50000.00',
    saldo: '50000.00',
    estado: 'Vencida',
    dias_mora: 10,
    ...extra,
  };
}

function pagina(resultados: api.CuotaPorCobrar[], extra: Partial<api.PaginaPorCobrar> = {}): api.PaginaPorCobrar {
  return {
    resultados,
    total: resultados.length,
    pagina: 1,
    tam: 25,
    paginas: 1,
    conteos: { todas: 12, vencida: 2, parcial: 1, pendiente: 9 },
    totales: { saldo: '2250000.00', vencido: '150000.00' },
    aseguradoras: [
      { id: 1, nombre: 'Aseguradora Uno' },
      { id: 2, nombre: 'Aseguradora Dos' },
    ],
    vendedores: [{ id: 4, nombre: 'Ana Vendedora' }],
    ...extra,
  };
}

function Ubicacion() {
  const { pathname, search } = useLocation();
  return <div data-testid="ubicacion">{pathname + search}</div>;
}

function montar(ruta = '/cobros') {
  // HU-035: las pestañas dependen de las acciones de la sesión (Por pagar a aseguradoras).
  return render(
    <ConSesion usuario={usuarioDePrueba('Cobros', ['dashboard', 'cobros'])}>
      <MemoryRouter initialEntries={[ruta]}>
        <Routes>
          <Route path="/cobros" element={<PorCobrarPage />} />
          <Route path="/polizas/:id" element={<div>cartera de la póliza</div>} />
        </Routes>
        <Ubicacion />
      </MemoryRouter>
    </ConSesion>,
  );
}

const ultimaConsulta = () => vi.mocked(api.listarPorCobrar).mock.lastCall?.[0];

beforeEach(() => {
  vi.mocked(api.listarPorCobrar)
    .mockReset()
    .mockResolvedValue(pagina([cuota(1), cuota(2, { estado: 'Pendiente', dias_mora: 0, etiqueta: '3/12' })]));
});

describe('HU-033 · Por cobrar', () => {
  it('lista las cuotas con sus columnas, contadores y totales', async () => {
    montar();
    const filas = await screen.findAllByTestId('cobro-fila');
    expect(filas).toHaveLength(2);
    const primera = filas[0];
    expect(within(primera).getByTestId('cobro-cuota')).toHaveTextContent('2/12');
    expect(within(primera).getByTestId('cobro-poliza')).toHaveTextContent('POL-1');
    expect(primera).toHaveTextContent('Autos/Vehículos · Livianos');
    expect(within(primera).getByTestId('cobro-cliente')).toHaveTextContent('Constructora Andina SAS');
    expect(within(primera).getByTestId('cobro-aseguradora')).toHaveTextContent('Aseguradora Uno');
    expect(within(primera).getByTestId('cobro-vence')).toHaveTextContent('05 Jun 2026');
    expect(within(primera).getByTestId('cobro-saldo')).toHaveTextContent('$ 50.000');
    expect(within(primera).getByTestId('cobro-estado')).toHaveTextContent('Vencida');
    expect(within(primera).getByTestId('cobro-mora')).toHaveTextContent('10 días');
    expect(within(filas[1]).getByTestId('cobro-mora')).toHaveTextContent('—');
    expect(screen.getByTestId('chip-cobro-vencida')).toHaveTextContent('2');
    expect(screen.getByTestId('por-cobrar-resumen')).toHaveTextContent('2 cuotas por cobrar');
    expect(screen.getByTestId('por-cobrar-saldo')).toHaveTextContent('$ 2.250.000');
    expect(screen.getByTestId('por-cobrar-vencido')).toHaveTextContent('$ 150.000');
  });

  it('los chips y los filtros van a la URL y a la consulta, y vuelven a la página 1', async () => {
    const usuario = userEvent.setup();
    montar('/cobros?pagina=2');
    await screen.findAllByTestId('cobro-fila');

    await usuario.click(screen.getByTestId('chip-cobro-vencida'));
    await elegirEnFiltro(usuario, 'por-cobrar-filtro-aseguradora', ['Aseguradora Dos']);
    await elegirEnFiltro(usuario, 'por-cobrar-filtro-vendedor', ['Ana Vendedora']);

    await waitFor(() =>
      expect(ultimaConsulta()).toMatchObject({
        estado: ['vencida'],
        aseguradora: { valores: [2], excluir: false },
        vendedor: { valores: [4], excluir: false },
        pagina: 1,
      }),
    );
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('/cobros?estado=vencida&aseguradora=2&vendedor=4');
  });

  it('HU-047 · varios estados a la vez, excluir aseguradoras y «Limpiar filtros»', async () => {
    const usuario = userEvent.setup();
    montar();
    await screen.findAllByTestId('cobro-fila');

    await usuario.click(screen.getByTestId('chip-cobro-vencida'));
    await usuario.click(screen.getByTestId('chip-cobro-parcial'));
    expect(screen.getByTestId('chip-cobro-vencida')).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByTestId('chip-cobro-parcial')).toHaveAttribute('aria-pressed', 'true');
    await elegirEnFiltro(usuario, 'por-cobrar-filtro-aseguradora', ['Aseguradora Uno'], { excluir: true });

    expect(screen.getByTestId('ubicacion')).toHaveTextContent('estado=vencida&estado=parcial&aseguradora_excluir=1');
    expect(screen.getByTestId('por-cobrar-filtro-aseguradora')).toHaveTextContent('Todas menos Aseguradora Uno');
    expect(screen.getByTestId('filtros-activos')).toHaveTextContent('2 filtros activos');

    await usuario.click(screen.getByTestId('filtros-limpiar'));
    await waitFor(() => expect(screen.getByTestId('ubicacion')).toHaveTextContent(/^\/cobros$/));
    expect(screen.getByTestId('chip-cobro-todas')).toHaveAttribute('aria-pressed', 'true');
  });

  it('el rango de vencimiento filtra por fechas', async () => {
    montar('/cobros?desde=2026-06-01&hasta=2026-06-30');
    await screen.findAllByTestId('cobro-fila');
    expect(ultimaConsulta()).toMatchObject({ desde: '2026-06-01', hasta: '2026-06-30' });
    expect(screen.getByTestId('por-cobrar-desde')).toHaveValue('2026-06-01');
  });

  it('busca por póliza o cliente tras dejar de escribir', async () => {
    const usuario = userEvent.setup();
    montar();
    await screen.findAllByTestId('cobro-fila');
    await usuario.type(screen.getByTestId('por-cobrar-buscador'), 'andina');
    await waitFor(() => expect(ultimaConsulta()).toMatchObject({ q: 'andina' }));
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('q=andina');
  });

  it('una fila lleva a la cartera de su póliza', async () => {
    const usuario = userEvent.setup();
    montar();
    const [fila] = await screen.findAllByTestId('cobro-fila');
    await usuario.click(within(fila).getByTestId('cobro-cliente'));
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('/polizas/71?tab=cobros');
  });

  it('pagina en el servidor', async () => {
    vi.mocked(api.listarPorCobrar).mockResolvedValue(pagina([cuota(1)], { total: 30, paginas: 2 }));
    const usuario = userEvent.setup();
    montar();
    await screen.findAllByTestId('cobro-fila');
    await usuario.click(screen.getByTestId('por-cobrar-pagina-siguiente'));
    await waitFor(() => expect(ultimaConsulta()).toMatchObject({ pagina: 2 }));
  });

  it('sin resultados con filtros ofrece limpiarlos; sin filtros lo dice', async () => {
    vi.mocked(api.listarPorCobrar).mockResolvedValue(pagina([]));
    const usuario = userEvent.setup();
    montar('/cobros?estado=parcial');
    expect(await screen.findByTestId('por-cobrar-vacio')).toHaveTextContent('Ninguna cuota cumple los filtros');
    await usuario.click(screen.getByTestId('btn-limpiar-filtros-cobro'));
    await waitFor(() => expect(screen.getByTestId('ubicacion')).toHaveTextContent(/^\/cobros$/));
    expect(await screen.findByTestId('por-cobrar-vacio')).toHaveTextContent('No hay cuotas por cobrar');
  });

  it('un error se muestra con reintentar', async () => {
    vi.mocked(api.listarPorCobrar).mockRejectedValueOnce(new ApiError(403, { mensaje: 'Tu rol no tiene permiso' }));
    const usuario = userEvent.setup();
    montar();
    expect(await screen.findByTestId('por-cobrar-error')).toHaveTextContent('Tu rol no tiene permiso');
    await act(async () => {
      await usuario.click(screen.getByRole('button', { name: 'Reintentar' }));
    });
    expect(await screen.findAllByTestId('cobro-fila')).toHaveLength(2);
  });
});

describe('HU-033 · filtros de Por cobrar en la URL', () => {
  it('lee y escribe sin los valores por defecto', () => {
    const vacio = api.leerPorCobrar(new URLSearchParams());
    expect(vacio).toEqual({
      q: '',
      estado: [],
      aseguradora: { valores: [], excluir: false },
      vendedor: { valores: [], excluir: false },
      desde: '',
      hasta: '',
      pagina: 1,
    });
    expect(api.escribirPorCobrar(vacio).toString()).toBe('');
    const lleno = api.leerPorCobrar(
      new URLSearchParams('q=ana&estado=vencida&aseguradora=3&vendedor=4&desde=2026-06-01&hasta=2026-06-30&pagina=2'),
    );
    expect(api.escribirPorCobrar(lleno).toString()).toBe(
      'q=ana&estado=vencida&aseguradora=3&vendedor=4&desde=2026-06-01&hasta=2026-06-30&pagina=2',
    );
    const varios = api.leerPorCobrar(new URLSearchParams('estado=vencida,parcial&aseguradora=1&aseguradora=2&vendedor_excluir=4'));
    expect(varios).toMatchObject({
      estado: ['vencida', 'parcial'],
      aseguradora: { valores: [1, 2], excluir: false },
      vendedor: { valores: [4], excluir: true },
    });
    expect(api.escribirPorCobrar(varios).toString()).toBe('estado=vencida&estado=parcial&aseguradora=1&aseguradora=2&vendedor_excluir=4');
  });

  it('descarta valores no válidos', () => {
    const raro = api.leerPorCobrar(new URLSearchParams('estado=otra&aseguradora=x&desde=ayer&pagina=-1'));
    expect(raro).toMatchObject({ estado: [], aseguradora: { valores: [] }, desde: '', pagina: 1 });
  });

  it('textoDeMora', () => {
    expect(api.textoDeMora(0)).toBe('—');
    expect(api.textoDeMora(1)).toBe('1 día');
    expect(api.textoDeMora(45)).toBe('45 días');
  });
});
