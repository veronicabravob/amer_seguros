/** HU-035 — Por pagar a aseguradoras: resumen, detalle con giro y comprobante. Datos ficticios. */

import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as api from '../../api/giros';
import { ConSesion } from '../../test/sesion';
import { usuarioDePrueba } from '../../test/usuario';
import CobrosTabs from './CobrosTabs';
import GiroPage from './GiroPage';
import PorPagarAseguradoraPage from './PorPagarAseguradoraPage';
import PorPagarPage from './PorPagarPage';
import { elegirEnFiltro } from '../../test/filtros';

vi.mock('../../api/giros', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/giros')>()),
  obtenerPorPagar: vi.fn(),
  obtenerDetallePorPagar: vi.fn(),
  registrarGiro: vi.fn(),
  listarGiros: vi.fn(),
  obtenerGiro: vi.fn(),
  anularGiro: vi.fn(),
}));

const saldo = (extra: Partial<api.SaldoAseguradora> = {}): api.SaldoAseguradora => ({
  aseguradora_id: 3,
  aseguradora: 'Seguros del Valle',
  nit: '860.002.184-6',
  gira_neto: false,
  recibido: '250000.00',
  girado: '100000.00',
  saldo: '150000.00',
  a_favor: '0.00',
  comision: '0.00',
  neto: '150000.00',
  cuotas: 2,
  desde: '2026-06-10',
  ...extra,
});

const cuota = (id: number, extra: Partial<api.CuotaPorGirar> = {}): api.CuotaPorGirar => ({
  cuota_id: id,
  etiqueta: `${id}/12`,
  poliza_id: 70,
  poliza_numero: 'GIR-1',
  cliente: 'Constructora Andina SAS',
  documento: '900.123.456-7',
  fecha_pago: '2026-06-10',
  recibos: ['RC01-000001'],
  recibido: '100000.00',
  girado: '0.00',
  pendiente: '100000.00',
  comision: '8333.00',
  neto: '91667.00',
  a_favor: false,
  ...extra,
});

const aseguradora = (gira_neto = false): api.AseguradoraGiro => ({
  id: 3,
  nombre: 'Seguros del Valle',
  nit: '860.002.184-6',
  cuenta_bancaria: 'Bancolombia 123',
  email: '',
  gira_neto,
});

const detalle = (extra: Partial<api.DetallePorPagar> = {}): api.DetallePorPagar => ({
  aseguradora: aseguradora(),
  cuotas: [cuota(1), cuota(2, { pendiente: '50000.00', recibido: '50000.00', neto: '50000.00' })],
  totales: { por_girar: '150000.00', a_favor: '0.00', saldo: '150000.00', comision: '0.00', neto: '150000.00', cuotas: 2 },
  puede_girar: true,
  ...extra,
});

const giroFila = (extra: Partial<api.GiroFila> = {}): api.GiroFila => ({
  id: 9,
  numero: 'GA-000001',
  fecha: '2026-06-15',
  aseguradora_id: 3,
  aseguradora: 'Seguros del Valle',
  medio: 'transferencia',
  medio_texto: 'Transferencia',
  referencia: 'TRF-1',
  gira_neto: false,
  total_primas: '100000.00',
  total_comision: '0.00',
  valor: '100000.00',
  estado: 'registrado',
  estado_texto: 'Registrado',
  ...extra,
});

const giro = (extra: Partial<api.Giro> = {}): api.Giro => ({
  ...giroFila(),
  observacion: 'Primer giro',
  aseguradora_detalle: aseguradora(),
  registrado_por: 'Julián Castro',
  registrado_en: '2026-06-15T10:00:00Z',
  motivo_anulacion: '',
  anulado_en: null,
  anulado_por: null,
  saldo_a_favor: '0.00',
  cuotas: [
    {
      cuota_id: 1,
      etiqueta: '1/12',
      poliza_id: 70,
      poliza_numero: 'GIR-1',
      cliente: 'Constructora Andina SAS',
      documento: '900.123.456-7',
      recibos: ['RC01-000001'],
      valor: '100000.00',
      comision: '0.00',
    },
  ],
  puede_anular: false,
  ...extra,
});

function Ubicacion() {
  const { pathname } = useLocation();
  return <div data-testid="ubicacion">{pathname}</div>;
}

function montar(ruta: string, rol = 'Cobros') {
  return render(
    <ConSesion usuario={usuarioDePrueba(rol, ['dashboard', 'cobros'])}>
      <MemoryRouter initialEntries={[ruta]}>
        <Routes>
          <Route path="/cobros/por-pagar" element={<PorPagarPage />} />
          <Route path="/cobros/por-pagar/:aseguradoraId" element={<PorPagarAseguradoraPage />} />
          <Route path="/cobros/giros/:id" element={<GiroPage />} />
          <Route path="/cobros/tabs" element={<CobrosTabs activa="recibos" />} />
        </Routes>
        <Ubicacion />
      </MemoryRouter>
    </ConSesion>,
  );
}

beforeEach(() => {
  vi.mocked(api.obtenerPorPagar).mockReset().mockResolvedValue({
    resultados: [saldo(), saldo({ aseguradora_id: 4, aseguradora: 'Previsora Andina', gira_neto: true, comision: '5000', neto: '45000', saldo: '50000', a_favor: '-20000', desde: null })],
    totales: { recibido: '300000', girado: '100000', saldo: '200000', cuotas: 3 },
  });
  vi.mocked(api.listarGiros).mockReset().mockResolvedValue({
    resultados: [giroFila(), giroFila({ id: 10, numero: 'GA-000002', estado: 'anulado', estado_texto: 'Anulado', total_comision: '5000' })],
    total: 2,
    pagina: 1,
    tam: 25,
    paginas: 2,
    aseguradoras: [{ id: 3, nombre: 'Seguros del Valle' }],
  });
  vi.mocked(api.obtenerDetallePorPagar).mockReset().mockResolvedValue(detalle());
  vi.mocked(api.registrarGiro).mockReset().mockResolvedValue(giro());
  vi.mocked(api.obtenerGiro).mockReset().mockResolvedValue(giro());
  vi.mocked(api.anularGiro).mockReset();
});

describe('HU-035 · pestañas', () => {
  it('muestra «Por pagar a aseguradoras» sólo con giros.registrar', () => {
    const { unmount } = montar('/cobros/tabs');
    expect(screen.getByTestId('tab-por-pagar')).toHaveAttribute('href', '/cobros/por-pagar');
    unmount();
    montar('/cobros/tabs', 'Asesor comercial');
    expect(screen.queryByTestId('tab-por-pagar')).not.toBeInTheDocument();
  });
});

describe('HU-035 · Por pagar a aseguradoras', () => {
  it('CA-1 · resume por aseguradora y lista los giros con filtro y páginas', async () => {
    const usuario = userEvent.setup();
    montar('/cobros/por-pagar');
    const filas = await screen.findAllByTestId('por-pagar-fila');
    expect(filas).toHaveLength(2);
    expect(screen.getByTestId('por-pagar-total')).toHaveTextContent('$ 200.000');
    expect(within(filas[0]).getByTestId('por-pagar-saldo')).toHaveTextContent('$ 150.000');
    expect(within(filas[0]).getByTestId('por-pagar-cuotas')).toHaveTextContent('2');
    expect(within(filas[1]).getByTestId('por-pagar-gira-neto')).toBeInTheDocument();
    expect(within(filas[1]).getByTestId('por-pagar-saldo')).toHaveTextContent('Neto $ 45.000');
    expect(within(filas[1]).getByTestId('por-pagar-saldo')).toHaveTextContent('A favor −$ 20.000');

    const giros = await screen.findAllByTestId('giro-fila');
    expect(within(giros[1]).getByTestId('giro-estado')).toHaveTextContent('Anulado');
    await elegirEnFiltro(usuario, 'giros-filtro-aseguradora', ['Seguros del Valle']);
    await waitFor(() =>
      expect(vi.mocked(api.listarGiros).mock.lastCall?.slice(0, 2)).toEqual([{ valores: [3], excluir: false }, 1]),
    );
    await usuario.click(screen.getByRole('button', { name: 'Página siguiente' }));
    await waitFor(() => expect(vi.mocked(api.listarGiros).mock.lastCall?.[1]).toBe(2));
    await usuario.click(screen.getByRole('button', { name: '1' }));
    await usuario.click(screen.getByRole('button', { name: 'Página anterior' }));

    await usuario.click(giros[0]);
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('/cobros/giros/9');
  });

  it('abre el detalle de una aseguradora y muestra los vacíos y errores', async () => {
    const usuario = userEvent.setup();
    montar('/cobros/por-pagar');
    await usuario.click((await screen.findAllByTestId('por-pagar-fila'))[0]);
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('/cobros/por-pagar/3');
  });

  it('sin saldos ni giros muestra los vacíos; un error permite reintentar', async () => {
    vi.mocked(api.obtenerPorPagar).mockRejectedValueOnce(new Error('Sin conexión')).mockResolvedValue({
      resultados: [],
      totales: { recibido: '0', girado: '0', saldo: '0', cuotas: 0 },
    });
    vi.mocked(api.listarGiros).mockResolvedValue({ resultados: [], total: 0, pagina: 1, tam: 25, paginas: 1, aseguradoras: [] });
    const usuario = userEvent.setup();
    montar('/cobros/por-pagar');
    expect(await screen.findByTestId('por-pagar-error')).toHaveTextContent('Sin conexión');
    await usuario.click(screen.getByRole('button', { name: 'Reintentar' }));
    expect(await screen.findByTestId('por-pagar-vacio')).toBeInTheDocument();
    expect(await screen.findByTestId('giros-vacio')).toBeInTheDocument();
  });
});

describe('HU-035 · detalle y registro del giro', () => {
  it('CA-3 · selecciona una cuota, cambia el valor a girar y registra el giro', async () => {
    const usuario = userEvent.setup();
    montar('/cobros/por-pagar/3');
    const filas = await screen.findAllByTestId('giro-cuota');
    expect(filas).toHaveLength(2);
    expect(screen.getByTestId('detalle-por-girar')).toHaveTextContent('$ 150.000');

    await usuario.click(within(filas[0]).getByTestId('giro-casilla'));
    const valor = within(filas[0]).getByTestId('giro-cuota-valor');
    expect(valor).toHaveValue('100.000');
    await usuario.clear(valor);
    await usuario.type(valor, '200.000');
    expect(screen.getByTestId('btn-registrar-giro')).toBeDisabled();
    await usuario.clear(valor);
    await usuario.type(valor, '40.000');
    expect(screen.getByTestId('giro-seleccion-total')).toHaveTextContent('$ 40.000');

    await usuario.click(screen.getByTestId('btn-registrar-giro'));
    expect(screen.getByTestId('giro-modal-valor')).toHaveTextContent('$ 40.000');
    await usuario.selectOptions(screen.getByTestId('giro-medio'), 'consignacion');
    await usuario.type(screen.getByTestId('giro-referencia'), 'TRF-998877');
    await usuario.type(screen.getByTestId('giro-observacion'), 'Abono');
    await usuario.click(screen.getByTestId('btn-confirmar-giro'));

    await waitFor(() => expect(api.registrarGiro).toHaveBeenCalled());
    expect(vi.mocked(api.registrarGiro).mock.lastCall?.[0]).toMatchObject({
      aseguradora_id: 3,
      medio: 'consignacion',
      referencia: 'TRF-998877',
      observacion: 'Abono',
      todo: false,
      cuotas: [{ cuota_id: 1, valor: '40000' }],
    });
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('/cobros/giros/9');
  });

  it('selecciona todas, las quita y un rechazo del API se muestra en el modal', async () => {
    vi.mocked(api.registrarGiro).mockRejectedValueOnce(
      new ApiError(422, { codigo: 'validacion', mensaje: 'Escribe la referencia del giro', campo: 'referencia' }),
    );
    vi.mocked(api.registrarGiro).mockRejectedValueOnce(
      new ApiError(422, { codigo: 'validacion', mensaje: 'Una de las cuotas no es de esta aseguradora', campo: 'cuotas' }),
    );
    const usuario = userEvent.setup();
    montar('/cobros/por-pagar/3');
    await screen.findAllByTestId('giro-cuota');
    await usuario.click(screen.getByTestId('giro-sel-todas'));
    expect(screen.getByTestId('giro-seleccion')).toHaveTextContent('2 cuotas');
    await usuario.click(screen.getByRole('button', { name: 'Quitar selección' }));
    expect(screen.queryByTestId('giro-seleccion')).not.toBeInTheDocument();
    await usuario.click(screen.getByTestId('giro-sel-todas'));
    await usuario.click(screen.getAllByTestId('giro-casilla')[1]);
    expect(screen.getByTestId('giro-seleccion')).toHaveTextContent('1 cuota');

    await usuario.click(screen.getByTestId('btn-registrar-giro'));
    await usuario.click(screen.getByTestId('btn-confirmar-giro'));
    expect(await screen.findByTestId('giro-referencia-error')).toHaveTextContent('Escribe la referencia del giro');
    await usuario.click(screen.getByTestId('btn-confirmar-giro'));
    expect(await screen.findByTestId('giro-error-cuotas')).toHaveTextContent('Una de las cuotas');
    await usuario.click(screen.getByRole('button', { name: 'Cancelar' }));
  });

  it('CA-4 y D5 · gira todo lo pendiente neto de comisión y descontando el saldo a favor', async () => {
    vi.mocked(api.obtenerDetallePorPagar).mockResolvedValue(
      detalle({
        aseguradora: aseguradora(true),
        cuotas: [
          cuota(1, { pendiente: '120000.00', comision: '10000.00', neto: '110000.00' }),
          cuota(2, { pendiente: '-20000.00', comision: '-1667.00', neto: '-18333.00', a_favor: true, recibos: [] }),
        ],
        totales: { por_girar: '120000', a_favor: '-20000', saldo: '100000', comision: '8333', neto: '91667', cuotas: 1 },
      }),
    );
    const usuario = userEvent.setup();
    montar('/cobros/por-pagar/3', 'Administrador');
    const filas = await screen.findAllByTestId('giro-cuota');
    expect(screen.getByTestId('detalle-gira-neto')).toBeInTheDocument();
    expect(screen.getByTestId('detalle-comision')).toHaveTextContent('−$ 8.333');
    expect(within(filas[1]).getByTestId('giro-cuota-a-favor')).toBeInTheDocument();
    expect(within(filas[1]).getByTestId('giro-casilla')).toBeDisabled();
    expect(within(filas[1])).toBeTruthy();

    await usuario.click(screen.getByTestId('btn-girar-todo'));
    expect(screen.getByTestId('giro-modal-seleccionado')).toHaveTextContent('$ 120.000');
    expect(screen.getByTestId('giro-modal-a-favor')).toHaveTextContent('−$ 20.000');
    expect(screen.getByTestId('giro-modal-comision')).toHaveTextContent('−$ 8.333');
    expect(screen.getByTestId('giro-modal-valor')).toHaveTextContent('$ 91.667');
    await usuario.type(screen.getByTestId('giro-referencia'), 'TRF-1');
    await usuario.click(screen.getByTestId('btn-confirmar-giro'));
    await waitFor(() => expect(vi.mocked(api.registrarGiro).mock.lastCall?.[0]).toMatchObject({ todo: true, cuotas: [] }));
  });

  it('sin cuotas por girar no deja girar; una aseguradora inexistente avisa', async () => {
    vi.mocked(api.obtenerDetallePorPagar).mockResolvedValueOnce(
      detalle({ cuotas: [], puede_girar: false, totales: { por_girar: '0', a_favor: '0', saldo: '0', comision: '0', neto: '0', cuotas: 0 } }),
    );
    const { unmount } = montar('/cobros/por-pagar/3');
    expect(await screen.findByTestId('por-pagar-sin-cuotas')).toBeInTheDocument();
    expect(screen.getByTestId('btn-girar-todo')).toBeDisabled();
    unmount();
    montar('/cobros/por-pagar/abc');
    expect(screen.getByTestId('por-pagar-no-encontrada')).toBeInTheDocument();
  });

  it('otro error del API se muestra y el botón volver regresa al resumen', async () => {
    vi.mocked(api.obtenerDetallePorPagar).mockRejectedValueOnce(new ApiError(500, { codigo: 'error', mensaje: 'Falla del servidor', campo: null }));
    const { unmount } = montar('/cobros/por-pagar/3');
    expect(await screen.findByText('Falla del servidor')).toBeInTheDocument();
    unmount();
    const usuario = userEvent.setup();
    montar('/cobros/por-pagar/3');
    await usuario.click(await screen.findByTestId('btn-volver-por-pagar'));
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('/cobros/por-pagar');
  });
});

describe('HU-035 · comprobante', () => {
  it('imprime el comprobante con las cuotas giradas', async () => {
    const imprimir = vi.spyOn(window, 'print').mockImplementation(() => {});
    const usuario = userEvent.setup();
    montar('/cobros/giros/9');
    expect(await screen.findByTestId('giro-numero')).toHaveTextContent('GA-000001');
    expect(screen.getByTestId('giro-referencia')).toHaveTextContent('TRF-1');
    expect(screen.getByTestId('giro-total')).toHaveTextContent('$ 100.000');
    expect(screen.getAllByTestId('giro-cuota')).toHaveLength(1);
    expect(screen.queryByTestId('btn-anular-giro')).not.toBeInTheDocument();
    await usuario.click(screen.getByTestId('btn-imprimir-giro'));
    expect(imprimir).toHaveBeenCalledTimes(1);
    await usuario.click(screen.getByTestId('btn-volver-giro'));
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('/cobros/por-pagar/3');
  });

  it('neto de comisión con saldo a favor muestra la comisión descontada', async () => {
    vi.mocked(api.obtenerGiro).mockResolvedValue(
      giro({ gira_neto: true, total_comision: '10000.00', valor: '90000.00', saldo_a_favor: '-20000.00', observacion: '' }),
    );
    montar('/cobros/giros/9');
    expect(await screen.findByTestId('giro-comision')).toHaveTextContent('−$ 10.000');
    expect(screen.getByTestId('giro-cuota-comision')).toBeInTheDocument();
    expect(screen.getByText(/incluye saldo a favor −\$ 20\.000/)).toBeInTheDocument();
  });

  it('D6 · la administradora anula el giro con un motivo', async () => {
    vi.mocked(api.obtenerGiro)
      .mockResolvedValueOnce(giro({ puede_anular: true }))
      .mockResolvedValue(
        giro({ estado: 'anulado', estado_texto: 'Anulado', motivo_anulacion: 'Transferencia devuelta', anulado_por: 'Laura Gómez', anulado_en: '2026-06-16T10:00:00Z' }),
      );
    vi.mocked(api.anularGiro)
      .mockRejectedValueOnce(new ApiError(422, { codigo: 'validacion', mensaje: 'Escribe el motivo', campo: 'motivo' }))
      .mockResolvedValue(giro());
    const usuario = userEvent.setup();
    montar('/cobros/giros/9', 'Administrador');
    await usuario.click(await screen.findByTestId('btn-anular-giro'));
    await usuario.click(screen.getByTestId('btn-confirmar-anular-giro'));
    expect(await screen.findByTestId('anular-giro-motivo-error')).toHaveTextContent('Escribe el motivo');
    await usuario.type(screen.getByTestId('anular-giro-motivo'), 'Transferencia devuelta');
    await usuario.click(screen.getByTestId('btn-confirmar-anular-giro'));
    expect(await screen.findByTestId('giro-anulado')).toHaveTextContent('ANULADO');
    expect(screen.getByTestId('giro-anulado')).toHaveTextContent('Transferencia devuelta');
    expect(api.anularGiro).toHaveBeenLastCalledWith(9, 'Transferencia devuelta');
  });

  it('un giro inexistente o un error se avisan', async () => {
    vi.mocked(api.obtenerGiro).mockRejectedValueOnce(new ApiError(404, { codigo: 'no_encontrado', mensaje: 'No existe', campo: null }));
    const { unmount } = montar('/cobros/giros/99');
    expect(await screen.findByTestId('giro-no-encontrado')).toBeInTheDocument();
    unmount();
    vi.mocked(api.obtenerGiro).mockRejectedValueOnce(new ApiError(500, { codigo: 'error', mensaje: 'Falla', campo: null }));
    montar('/cobros/giros/9');
    expect(await screen.findByText('Falla')).toBeInTheDocument();
  });
});

describe('HU-035 · comisión oculta sin comisiones.ver (HU-020 RN-2)', () => {
  it('Cobros ve el neto a girar sin la comisión en el detalle, el modal y el comprobante', async () => {
    vi.mocked(api.obtenerDetallePorPagar).mockResolvedValue(
      detalle({
        aseguradora: aseguradora(true),
        cuotas: [cuota(1, { pendiente: '60000.00', comision: null, neto: '55000.00' })],
        totales: { por_girar: '60000', a_favor: '0', saldo: '60000', comision: null, neto: '55000', cuotas: 1 },
      }),
    );
    vi.mocked(api.obtenerGiro).mockResolvedValue(giro({ gira_neto: true, total_comision: null, valor: '55000.00' }));
    const usuario = userEvent.setup();
    const { unmount } = montar('/cobros/por-pagar/3');
    await screen.findAllByTestId('giro-cuota');
    expect(screen.queryByTestId('detalle-comision')).not.toBeInTheDocument();
    expect(screen.queryByTestId('giro-cuota-comision')).not.toBeInTheDocument();
    expect(screen.getByTestId('detalle-neto')).toHaveTextContent('$ 55.000');
    await usuario.click(screen.getByTestId('btn-girar-todo'));
    expect(screen.queryByTestId('giro-modal-comision')).not.toBeInTheDocument();
    expect(screen.getByTestId('giro-modal-valor')).toHaveTextContent('$ 55.000');
    unmount();
    montar('/cobros/giros/9');
    expect(await screen.findByTestId('giro-total')).toHaveTextContent('$ 55.000');
    expect(screen.queryByTestId('giro-comision')).not.toBeInTheDocument();
    expect(screen.getByText(/neto de comisión/)).toBeInTheDocument();
  });

  it('el historial muestra la columna de comisión sólo a la administradora', async () => {
    const { unmount } = montar('/cobros/por-pagar');
    await screen.findAllByTestId('giro-fila');
    expect(screen.queryByRole('columnheader', { name: 'Comisión' })).not.toBeInTheDocument();
    unmount();
    montar('/cobros/por-pagar', 'Administrador');
    await screen.findAllByTestId('giro-fila');
    expect(screen.getByRole('columnheader', { name: 'Comisión' })).toBeInTheDocument();
  });
});

describe('HU-035 · utilidades', () => {
  it('valorValido acepta entre 1 y el pendiente', () => {
    expect(api.valorValido('40.000', '100000.00')).toBe(true);
    expect(api.valorValido('100.000', '100000.00')).toBe(true);
    expect(api.valorValido('100.001', '100000.00')).toBe(false);
    expect(api.valorValido('0', '100000.00')).toBe(false);
    expect(api.valorValido('', '100000.00')).toBe(false);
    expect(api.valorValido('abc', '100000.00')).toBe(false);
  });

  it('previsualizarGiro suma lo elegido, descuenta el saldo a favor y la comisión', () => {
    const cuotas = [
      cuota(1, { pendiente: '120000', comision: '10000', neto: '110000' }),
      cuota(2, { pendiente: '-20000', comision: '-1667', neto: '-18333', a_favor: true }),
      cuota(3),
    ];
    expect(api.previsualizarGiro(cuotas, { 1: '60000', 3: 'x' }, true)).toEqual({
      seleccionado: 60000,
      aFavor: -20000,
      primas: 40000,
      comision: 3333,
      valor: 36667,
      cuotas: 1,
    });
    expect(api.previsualizarGiro(cuotas, { 1: '120000' }, false).comision).toBe(0);
    expect(api.claseDeGiro('anulado')).toBe('st-vencida');
    expect(api.claseDeGiro('registrado')).toBe('st-vigente');
  });
});
