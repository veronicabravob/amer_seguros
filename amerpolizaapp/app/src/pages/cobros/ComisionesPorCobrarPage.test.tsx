/** HU-036 — Comisiones por cobrar: resumen, detalle con registro del pago y comprobante. Datos ficticios. */

import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as api from '../../api/comisionesPorCobrar';
import { ConSesion } from '../../test/sesion';
import { usuarioDePrueba } from '../../test/usuario';
import CobrosTabs from './CobrosTabs';
import ComisionesAseguradoraPage from './ComisionesAseguradoraPage';
import ComisionesPorCobrarPage from './ComisionesPorCobrarPage';
import PagoComisionPage from './PagoComisionPage';
import { elegirEnFiltro } from '../../test/filtros';

vi.mock('../../api/comisionesPorCobrar', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/comisionesPorCobrar')>()),
  obtenerComisionesPorCobrar: vi.fn(),
  obtenerDetalleComisiones: vi.fn(),
  registrarPagoComision: vi.fn(),
  listarPagosComision: vi.fn(),
  obtenerPagoComision: vi.fn(),
  anularPagoComision: vi.fn(),
}));

const fila = (extra: Partial<api.ComisionAseguradora> = {}): api.ComisionAseguradora => ({
  aseguradora_id: 3,
  aseguradora: 'Seguros del Valle',
  nit: '860.002.184-6',
  gira_neto: false,
  causada: '25000.00',
  cobrada: '10000.00',
  cobrada_giros: '0.00',
  por_cobrar: '15000.00',
  cobrado_de_mas: '0.00',
  cuotas: 2,
  desde: '2026-06-10',
  ...extra,
});

const cuota = (id: number, extra: Partial<api.CuotaComision> = {}): api.CuotaComision => ({
  cuota_id: id,
  etiqueta: `${id}/12`,
  poliza_id: 70,
  poliza_numero: 'COM-1',
  cliente: 'Constructora Andina SAS',
  documento: '900.123.456-7',
  estado_poliza: 'vigente',
  fecha_pago: '2026-06-10',
  vias: ['Aseguradora directo'],
  pagado: '100000.00',
  bruta: '12500.00',
  retenciones: '2500.00',
  causada: '10000.00',
  cobrada_pagos: '0.00',
  cobrada_giros: '0.00',
  cobrada: '0.00',
  por_cobrar: '10000.00',
  cobrado_de_mas: false,
  ...extra,
});

const aseguradora = {
  id: 3,
  nombre: 'Seguros del Valle',
  nit: '860.002.184-6',
  cuenta_bancaria: '',
  email: '',
  gira_neto: false,
};

const detalle = (extra: Partial<api.DetalleComisiones> = {}): api.DetalleComisiones => ({
  aseguradora,
  cuotas: [cuota(1), cuota(2, { pagado: '50000.00', bruta: '6250.00', retenciones: '1250.00', causada: '5000.00', por_cobrar: '5000.00', vias: ['AMER'] })],
  totales: { causada: '15000', cobrada: '0', cobrada_giros: '0', por_cobrar: '15000', cobrado_de_mas: '0', saldo: '15000', cuotas: 2 },
  puede_registrar: true,
  ...extra,
});

const pagoFila = (extra: Partial<api.PagoComisionFila> = {}): api.PagoComisionFila => ({
  id: 9,
  numero: 'PC-000001',
  fecha: '2026-06-15',
  aseguradora_id: 3,
  aseguradora: 'Seguros del Valle',
  medio: 'transferencia',
  medio_texto: 'Transferencia',
  referencia: 'CONS-1',
  valor: '4000.00',
  retenciones: '0.00',
  estado: 'registrado',
  estado_texto: 'Registrado',
  ...extra,
});

const pago = (extra: Partial<api.PagoComision> = {}): api.PagoComision => ({
  ...pagoFila(),
  observacion: 'Consignación de junio',
  aseguradora_detalle: aseguradora,
  registrado_por: 'Laura Gómez',
  registrado_en: '2026-06-15T10:00:00Z',
  motivo_anulacion: '',
  anulado_en: null,
  anulado_por: null,
  cobrado_de_mas: '0.00',
  cuotas: [
    { cuota_id: 1, etiqueta: '1/12', poliza_id: 70, poliza_numero: 'COM-1', cliente: 'Constructora Andina SAS', documento: '900.123.456-7', valor: '4000.00' },
  ],
  puede_anular: false,
  ...extra,
});

function Ubicacion() {
  const { pathname } = useLocation();
  return <div data-testid="ubicacion">{pathname}</div>;
}

function montar(ruta: string, rol = 'Administrador') {
  return render(
    <ConSesion usuario={usuarioDePrueba(rol, ['dashboard', 'cobros'])}>
      <MemoryRouter initialEntries={[ruta]}>
        <Routes>
          <Route path="/cobros/comisiones" element={<ComisionesPorCobrarPage />} />
          <Route path="/cobros/comisiones/:aseguradoraId" element={<ComisionesAseguradoraPage />} />
          <Route path="/cobros/pagos-comision/:id" element={<PagoComisionPage />} />
          <Route path="/cobros/tabs" element={<CobrosTabs activa="comisiones" />} />
        </Routes>
        <Ubicacion />
      </MemoryRouter>
    </ConSesion>,
  );
}

beforeEach(() => {
  vi.mocked(api.obtenerComisionesPorCobrar).mockReset().mockResolvedValue({
    resultados: [
      fila(),
      fila({ aseguradora_id: 4, aseguradora: 'Previsora Andina', gira_neto: true, cobrada_giros: '3000', cobrado_de_mas: '-2000', desde: null }),
    ],
    totales: { causada: '40000', cobrada: '13000', cobrada_giros: '3000', por_cobrar: '27000', cuotas: 3 },
  });
  vi.mocked(api.listarPagosComision).mockReset().mockResolvedValue({
    resultados: [pagoFila(), pagoFila({ id: 10, numero: 'PC-000002', estado: 'anulado', estado_texto: 'Anulado', retenciones: '440' })],
    total: 2,
    pagina: 1,
    tam: 25,
    paginas: 2,
    aseguradoras: [{ id: 3, nombre: 'Seguros del Valle' }],
  });
  vi.mocked(api.obtenerDetalleComisiones).mockReset().mockResolvedValue(detalle());
  vi.mocked(api.registrarPagoComision).mockReset().mockResolvedValue(pago());
  vi.mocked(api.obtenerPagoComision).mockReset().mockResolvedValue(pago());
  vi.mocked(api.anularPagoComision).mockReset();
});

describe('HU-036 · pestañas', () => {
  it('muestra «Comisiones por cobrar» sólo con comisiones.cobrar', () => {
    const { unmount } = montar('/cobros/tabs');
    expect(screen.getByTestId('tab-comisiones')).toHaveAttribute('href', '/cobros/comisiones');
    expect(screen.getByTestId('tab-comisiones')).toHaveAttribute('aria-current', 'page');
    unmount();
    montar('/cobros/tabs', 'Cobros');
    expect(screen.queryByTestId('tab-comisiones')).not.toBeInTheDocument();
    expect(screen.getByTestId('tab-por-pagar')).toBeInTheDocument();
  });
});

describe('HU-036 · Comisiones por cobrar', () => {
  it('CA-2 · resume por aseguradora y lista los pagos con filtro y páginas', async () => {
    const usuario = userEvent.setup();
    montar('/cobros/comisiones');
    const filas = await screen.findAllByTestId('comisiones-fila');
    expect(filas).toHaveLength(2);
    expect(screen.getByTestId('comisiones-total')).toHaveTextContent('$ 27.000');
    expect(within(filas[0]).getByTestId('comisiones-causada')).toHaveTextContent('$ 25.000');
    expect(within(filas[0]).getByTestId('comisiones-por-cobrar')).toHaveTextContent('$ 15.000');
    expect(within(filas[0]).getByTestId('comisiones-cuotas')).toHaveTextContent('2');
    expect(within(filas[1]).getByTestId('comisiones-cobrada-giros')).toHaveTextContent('En giros netos $ 3.000');
    expect(within(filas[1]).getByTestId('comisiones-por-cobrar')).toHaveTextContent('Cobrado de más −$ 2.000');

    const pagos = await screen.findAllByTestId('pago-comision-fila');
    expect(within(pagos[1]).getByTestId('pago-comision-estado')).toHaveTextContent('Anulado');
    await elegirEnFiltro(usuario, 'pagos-comision-filtro-aseguradora', ['Seguros del Valle']);
    await waitFor(() =>
      expect(vi.mocked(api.listarPagosComision).mock.lastCall?.slice(0, 2)).toEqual([{ valores: [3], excluir: false }, 1]),
    );
    await usuario.click(screen.getByRole('button', { name: 'Página siguiente' }));
    await waitFor(() => expect(vi.mocked(api.listarPagosComision).mock.lastCall?.[1]).toBe(2));
    await usuario.click(screen.getByRole('button', { name: '1' }));
    await usuario.click(screen.getByRole('button', { name: 'Página anterior' }));

    await usuario.click(pagos[0]);
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('/cobros/pagos-comision/9');
  });

  it('abre el detalle de una aseguradora', async () => {
    const usuario = userEvent.setup();
    montar('/cobros/comisiones');
    await usuario.click((await screen.findAllByTestId('comisiones-fila'))[0]);
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('/cobros/comisiones/3');
  });

  it('sin comisiones ni pagos muestra los vacíos; un error permite reintentar', async () => {
    vi.mocked(api.obtenerComisionesPorCobrar).mockRejectedValueOnce(new Error('Sin conexión')).mockResolvedValue({
      resultados: [],
      totales: { causada: '0', cobrada: '0', cobrada_giros: '0', por_cobrar: '0', cuotas: 0 },
    });
    vi.mocked(api.listarPagosComision).mockResolvedValue({ resultados: [], total: 0, pagina: 1, tam: 25, paginas: 1, aseguradoras: [] });
    const usuario = userEvent.setup();
    montar('/cobros/comisiones');
    expect(await screen.findByTestId('comisiones-error')).toHaveTextContent('Sin conexión');
    await usuario.click(screen.getByRole('button', { name: 'Reintentar' }));
    expect(await screen.findByTestId('comisiones-vacio')).toBeInTheDocument();
    expect(await screen.findByTestId('pagos-comision-vacio')).toBeInTheDocument();
  });
});

describe('HU-036 · detalle y registro del pago', () => {
  it('CA-3 · selecciona una cuota, cambia el valor y registra el pago con retenciones', async () => {
    const usuario = userEvent.setup();
    montar('/cobros/comisiones/3');
    const filas = await screen.findAllByTestId('comision-cuota');
    expect(filas).toHaveLength(2);
    expect(screen.getByTestId('detalle-por-cobrar')).toHaveTextContent('$ 15.000');
    expect(within(filas[0]).getByTestId('comision-cuota-causada')).toHaveTextContent('Bruta $ 12.500 · Ret. $ 2.500');

    await usuario.click(within(filas[0]).getByTestId('comision-casilla'));
    const valor = within(filas[0]).getByTestId('comision-cuota-valor');
    expect(valor).toHaveValue('10.000');
    await usuario.clear(valor);
    await usuario.type(valor, '20.000');
    expect(screen.getByTestId('btn-registrar-pago-comision')).toBeDisabled();
    await usuario.clear(valor);
    await usuario.type(valor, '4.000');
    expect(screen.getByTestId('comision-seleccion-total')).toHaveTextContent('$ 4.000');

    await usuario.click(screen.getByTestId('btn-registrar-pago-comision'));
    expect(screen.getByTestId('pago-comision-modal-valor')).toHaveTextContent('$ 4.000');
    expect(screen.queryByTestId('pago-comision-recibido')).not.toBeInTheDocument();
    await usuario.selectOptions(screen.getByTestId('pago-comision-medio'), 'consignacion');
    await usuario.type(screen.getByTestId('pago-comision-referencia'), 'CONS-998877');
    await usuario.type(screen.getByTestId('pago-comision-retenciones'), '440');
    await usuario.type(screen.getByTestId('pago-comision-observacion'), 'Junio');
    await usuario.click(screen.getByTestId('btn-confirmar-pago-comision'));

    await waitFor(() => expect(api.registrarPagoComision).toHaveBeenCalled());
    expect(vi.mocked(api.registrarPagoComision).mock.lastCall?.[0]).toMatchObject({
      aseguradora_id: 3,
      medio: 'consignacion',
      referencia: 'CONS-998877',
      retenciones: '440',
      observacion: 'Junio',
      todo: false,
      valor: null,
      cuotas: [{ cuota_id: 1, valor: '4000' }],
    });
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('/cobros/pagos-comision/9');
  });

  it('selecciona todas, las quita y un rechazo del API se muestra en el modal', async () => {
    vi.mocked(api.registrarPagoComision)
      .mockRejectedValueOnce(new ApiError(422, { codigo: 'validacion', mensaje: 'Escribe la referencia del pago', campo: 'referencia' }))
      .mockRejectedValueOnce(new ApiError(422, { codigo: 'validacion', mensaje: 'Una de las cuotas no es de esta aseguradora', campo: 'cuotas' }));
    const usuario = userEvent.setup();
    montar('/cobros/comisiones/3');
    await screen.findAllByTestId('comision-cuota');
    await usuario.click(screen.getByTestId('comision-sel-todas'));
    expect(screen.getByTestId('comision-seleccion')).toHaveTextContent('2 cuotas');
    await usuario.click(screen.getByRole('button', { name: 'Quitar selección' }));
    expect(screen.queryByTestId('comision-seleccion')).not.toBeInTheDocument();
    await usuario.click(screen.getByTestId('comision-sel-todas'));
    await usuario.click(screen.getAllByTestId('comision-casilla')[1]);
    expect(screen.getByTestId('comision-seleccion')).toHaveTextContent('1 cuota');

    await usuario.click(screen.getByTestId('btn-registrar-pago-comision'));
    await usuario.click(screen.getByTestId('btn-confirmar-pago-comision'));
    expect(await screen.findByTestId('pago-comision-referencia-error')).toHaveTextContent('Escribe la referencia del pago');
    await usuario.click(screen.getByTestId('btn-confirmar-pago-comision'));
    expect(await screen.findByTestId('pago-comision-error-cuotas')).toHaveTextContent('Una de las cuotas');
    await usuario.click(screen.getByRole('button', { name: 'Cancelar' }));
  });

  it('D4 y D5 · todo lo pendiente con un valor recibido menor y el cobrado de más descontado', async () => {
    vi.mocked(api.obtenerDetalleComisiones).mockResolvedValue(
      detalle({
        cuotas: [
          cuota(1, { por_cobrar: '20000.00', causada: '20000.00', vias: ['AMER', 'Aseguradora directo'], fecha_pago: null }),
          cuota(2, { por_cobrar: '-5000.00', causada: '0.00', cobrada: '5000.00', cobrada_pagos: '5000.00', retenciones: '0.00', cobrado_de_mas: true }),
          cuota(3, { por_cobrar: '0.00', cobrada: '10000.00', cobrada_giros: '10000.00' }),
        ],
        totales: { causada: '30000', cobrada: '15000', cobrada_giros: '10000', por_cobrar: '20000', cobrado_de_mas: '-5000', saldo: '15000', cuotas: 1 },
      }),
    );
    vi.mocked(api.registrarPagoComision).mockRejectedValueOnce(
      new ApiError(422, { codigo: 'validacion', mensaje: 'El valor recibido debe ser mayor que cero', campo: 'valor' }),
    );
    const usuario = userEvent.setup();
    montar('/cobros/comisiones/3');
    const filas = await screen.findAllByTestId('comision-cuota');
    expect(screen.getByTestId('detalle-de-mas')).toHaveTextContent('−$ 5.000');
    expect(screen.getByTestId('detalle-cobrada')).toBeInTheDocument();
    expect(within(filas[1]).getByTestId('comision-cuota-de-mas')).toBeInTheDocument();
    expect(within(filas[1]).getByTestId('comision-casilla')).toBeDisabled();
    expect(within(filas[2]).getByTestId('comision-cuota-cobrada')).toHaveTextContent('En giros $ 10.000');
    expect(within(filas[2])).toBeTruthy();

    await usuario.click(screen.getByTestId('btn-cobrar-todo'));
    expect(screen.getByTestId('pago-comision-modal-seleccionado')).toHaveTextContent('$ 20.000');
    expect(screen.getByTestId('pago-comision-modal-de-mas')).toHaveTextContent('−$ 5.000');
    expect(screen.getByTestId('pago-comision-modal-valor')).toHaveTextContent('$ 15.000');
    const recibido = screen.getByTestId('pago-comision-recibido');
    expect(recibido).toHaveValue('15.000');
    await usuario.type(screen.getByTestId('pago-comision-referencia'), 'CONS-1');
    await usuario.clear(recibido);
    await usuario.type(recibido, '0');
    await usuario.click(screen.getByTestId('btn-confirmar-pago-comision'));
    expect(await screen.findByTestId('pago-comision-recibido-error')).toHaveTextContent('El valor recibido');
    await usuario.clear(recibido);
    await usuario.type(recibido, '12.000');
    await usuario.click(screen.getByTestId('btn-confirmar-pago-comision'));
    await waitFor(() =>
      expect(vi.mocked(api.registrarPagoComision).mock.lastCall?.[0]).toMatchObject({ todo: true, valor: '12000', cuotas: [], retenciones: null }),
    );
  });

  it('todo lo pendiente sin cambiar el valor manda valor nulo', async () => {
    const usuario = userEvent.setup();
    montar('/cobros/comisiones/3');
    await screen.findAllByTestId('comision-cuota');
    await usuario.click(screen.getByTestId('btn-cobrar-todo'));
    await usuario.type(screen.getByTestId('pago-comision-referencia'), 'CONS-2');
    await usuario.click(screen.getByTestId('btn-confirmar-pago-comision'));
    await waitFor(() => expect(vi.mocked(api.registrarPagoComision).mock.lastCall?.[0]).toMatchObject({ todo: true, valor: null }));
  });

  it('muestra también las cuotas cobradas al pedirlo', async () => {
    const usuario = userEvent.setup();
    montar('/cobros/comisiones/3');
    await screen.findAllByTestId('comision-cuota');
    await usuario.click(screen.getByTestId('comisiones-ver-saldadas'));
    await waitFor(() => expect(vi.mocked(api.obtenerDetalleComisiones).mock.lastCall?.slice(0, 2)).toEqual([3, true]));
  });

  it('sin comisiones por cobrar no deja registrar; una aseguradora inexistente avisa', async () => {
    vi.mocked(api.obtenerDetalleComisiones).mockResolvedValueOnce(
      detalle({
        aseguradora: { ...aseguradora, gira_neto: true },
        cuotas: [],
        puede_registrar: false,
        totales: { causada: '0', cobrada: '0', cobrada_giros: '0', por_cobrar: '0', cobrado_de_mas: '0', saldo: '0', cuotas: 0 },
      }),
    );
    const { unmount } = montar('/cobros/comisiones/3');
    expect(await screen.findByTestId('comisiones-sin-cuotas')).toBeInTheDocument();
    expect(screen.getByTestId('btn-cobrar-todo')).toBeDisabled();
    expect(screen.getByText(/Gira neto/)).toBeInTheDocument();
    unmount();
    montar('/cobros/comisiones/abc');
    expect(screen.getByTestId('comisiones-no-encontrada')).toBeInTheDocument();
  });

  it('otro error del API se muestra y el botón volver regresa al resumen', async () => {
    vi.mocked(api.obtenerDetalleComisiones).mockRejectedValueOnce(new ApiError(500, { codigo: 'error', mensaje: 'Falla del servidor', campo: null }));
    const { unmount } = montar('/cobros/comisiones/3');
    expect(await screen.findByText('Falla del servidor')).toBeInTheDocument();
    unmount();
    const usuario = userEvent.setup();
    montar('/cobros/comisiones/3');
    await usuario.click(await screen.findByTestId('btn-volver-comisiones'));
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('/cobros/comisiones');
  });
});

describe('HU-036 · comprobante', () => {
  it('imprime el comprobante con las cuotas cobradas', async () => {
    const imprimir = vi.spyOn(window, 'print').mockImplementation(() => {});
    const usuario = userEvent.setup();
    montar('/cobros/pagos-comision/9');
    expect(await screen.findByTestId('pago-comision-numero')).toHaveTextContent('PC-000001');
    expect(screen.getByTestId('pago-comision-referencia')).toHaveTextContent('CONS-1');
    expect(screen.getByTestId('pago-comision-total')).toHaveTextContent('$ 4.000');
    expect(screen.getByTestId('pago-comision-observacion')).toHaveTextContent('Consignación de junio');
    expect(screen.getAllByTestId('pago-comision-cuota')).toHaveLength(1);
    expect(screen.queryByTestId('btn-anular-pago-comision')).not.toBeInTheDocument();
    await usuario.click(screen.getByTestId('btn-imprimir-pago-comision'));
    expect(imprimir).toHaveBeenCalledTimes(1);
    await usuario.click(screen.getByTestId('btn-volver-pago-comision'));
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('/cobros/comisiones/3');
  });

  it('muestra las retenciones y el cobrado de más descontado', async () => {
    vi.mocked(api.obtenerPagoComision).mockResolvedValue(
      pago({
        retenciones: '440.00',
        cobrado_de_mas: '-5000.00',
        observacion: '',
        cuotas: [
          { cuota_id: 1, etiqueta: '1/12', poliza_id: 70, poliza_numero: 'COM-1', cliente: 'A', documento: '1', valor: '-5000.00' },
          { cuota_id: 2, etiqueta: '2/12', poliza_id: 70, poliza_numero: 'COM-1', cliente: 'A', documento: '1', valor: '9000.00' },
        ],
      }),
    );
    montar('/cobros/pagos-comision/9');
    expect(await screen.findByTestId('pago-comision-retenciones')).toHaveTextContent('$ 440');
    expect(screen.getByText(/descuenta −\$ 5\.000 cobrados de más/)).toBeInTheDocument();
    expect(screen.getByText('Cobrado de más descontado')).toBeInTheDocument();
  });

  it('D6 · la administradora anula el pago con un motivo', async () => {
    vi.mocked(api.obtenerPagoComision)
      .mockResolvedValueOnce(pago({ puede_anular: true }))
      .mockResolvedValue(
        pago({ estado: 'anulado', estado_texto: 'Anulado', motivo_anulacion: 'Consignación de otra agencia', anulado_por: 'Laura Gómez', anulado_en: '2026-06-16T10:00:00Z' }),
      );
    vi.mocked(api.anularPagoComision)
      .mockRejectedValueOnce(new ApiError(422, { codigo: 'validacion', mensaje: 'Escribe el motivo', campo: 'motivo' }))
      .mockResolvedValue(pago());
    const usuario = userEvent.setup();
    montar('/cobros/pagos-comision/9');
    await usuario.click(await screen.findByTestId('btn-anular-pago-comision'));
    await usuario.click(screen.getByTestId('btn-confirmar-anular-pago-comision'));
    expect(await screen.findByTestId('anular-pago-comision-motivo-error')).toHaveTextContent('Escribe el motivo');
    await usuario.type(screen.getByTestId('anular-pago-comision-motivo'), 'Consignación de otra agencia');
    await usuario.click(screen.getByTestId('btn-confirmar-anular-pago-comision'));
    expect(await screen.findByTestId('pago-comision-anulado')).toHaveTextContent('ANULADO');
    expect(screen.getByTestId('pago-comision-anulado')).toHaveTextContent('Consignación de otra agencia');
    expect(api.anularPagoComision).toHaveBeenLastCalledWith(9, 'Consignación de otra agencia');
  });

  it('un pago inexistente o un error se avisan', async () => {
    vi.mocked(api.obtenerPagoComision).mockRejectedValueOnce(new ApiError(404, { codigo: 'no_encontrado', mensaje: 'No existe', campo: null }));
    const { unmount } = montar('/cobros/pagos-comision/99');
    expect(await screen.findByTestId('pago-comision-no-encontrado')).toBeInTheDocument();
    unmount();
    vi.mocked(api.obtenerPagoComision).mockRejectedValueOnce(new ApiError(500, { codigo: 'error', mensaje: 'Falla', campo: null }));
    montar('/cobros/pagos-comision/9');
    expect(await screen.findByText('Falla')).toBeInTheDocument();
  });
});

describe('HU-036 · utilidades', () => {
  it('previsualizarPagoComision suma lo elegido y descuenta lo cobrado de más', () => {
    const cuotas = [cuota(1, { por_cobrar: '20000' }), cuota(2, { por_cobrar: '-5000', cobrado_de_mas: true }), cuota(3)];
    expect(api.previsualizarPagoComision(cuotas, { 1: '12000', 3: 'x' })).toEqual({ seleccionado: 12000, deMas: -5000, valor: 7000, cuotas: 1 });
  });
});
