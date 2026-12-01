/** HU-034 — Cobros → Recibos y caja, recibo imprimible y cuadre. */

import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as api from '../../api/recibos';
import { ConSesion } from '../../test/sesion';
import { usuarioDePrueba } from '../../test/usuario';
import CuadrePage from './CuadrePage';
import ReciboPage from './ReciboPage';
import RecibosCajaPage from './RecibosCajaPage';
import { elegirEnFiltro } from '../../test/filtros';

vi.mock('../../api/recibos', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/recibos')>()),
  listarRecibos: vi.fn(),
  obtenerRecibo: vi.fn(),
  anularRecibo: vi.fn(),
  obtenerCaja: vi.fn(),
  cerrarCaja: vi.fn(),
  listarCuadres: vi.fn(),
  obtenerCuadre: vi.fn(),
}));

const fila = (id: number, extra: Partial<api.ReciboFila> = {}): api.ReciboFila => ({
  id,
  numero: `RC01-00000${id}`,
  fecha: '2026-06-15',
  sede_id: 1,
  sede: 'Duitama',
  cliente_id: 5,
  cliente: 'Constructora Andina SAS',
  documento: '900.123.456-7',
  polizas: ['POL-1'],
  valor: '150000.00',
  medio: 'efectivo',
  medio_texto: 'Efectivo',
  estado: 'emitido',
  estado_texto: 'Emitido',
  cuadre_id: null,
  cuadre_fecha: null,
  ...extra,
});

const caja = (extra: Partial<api.Caja> = {}): api.Caja => ({
  estado: 'Abierta',
  sede_id: 1,
  sede: 'Duitama',
  fecha: '2026-06-15',
  desde: '2026-06-15',
  recibos: [fila(1), fila(2, { medio: 'transferencia', medio_texto: 'Transferencia', valor: '300000.00' })],
  anulaciones: [],
  total_recibido: '450000.00',
  total_anulado: '0',
  total_neto: '450000.00',
  efectivo_esperado: '150000.00',
  por_medio: [
    { medio: 'efectivo', medio_texto: 'Efectivo', recibido: '150000', anulado: '0', neto: '150000', recibos: 1 },
    { medio: 'transferencia', medio_texto: 'Transferencia', recibido: '300000', anulado: '0', neto: '300000', recibos: 1 },
  ],
  cerrada_hoy_id: null,
  puede_cerrar: true,
  sedes: [
    { id: 1, nombre: 'Duitama' },
    { id: 2, nombre: 'Tunja' },
  ],
  ...extra,
});

const cuadre = (extra: Partial<api.Cuadre> = {}): api.Cuadre => ({
  id: 4,
  estado: 'Cerrado',
  sede_id: 1,
  sede: 'Duitama',
  fecha: '2026-06-15',
  total_recibido: '450000',
  total_anulado: '100000',
  total_neto: '350000',
  efectivo_esperado: '150000',
  efectivo_contado: '140000',
  diferencia: '-10000',
  cerrado_por: 'Julián Castro',
  cerrado_en: '2026-06-15T22:00:00Z',
  observacion: 'Faltó un billete',
  por_medio: caja().por_medio,
  recibos: [fila(1), fila(2, { estado: 'anulado', estado_texto: 'Anulado' })],
  anulaciones: [{ ...fila(3, { estado: 'anulado', estado_texto: 'Anulado' }), anulado_en: null, motivo_anulacion: 'Error' }],
  ...extra,
});

const recibo = (extra: Partial<api.Recibo> = {}): api.Recibo => ({
  ...fila(1),
  consecutivo: 1,
  tipo_documento: 'NIT',
  referencia: 'Caja 1',
  sede_detalle: { nombre: 'Duitama', direccion: 'Cra 1 # 2-3', ciudad: 'Duitama', telefono: '+57 608', correo: 'd@amer.com' },
  emitido_por: 'Julián Castro',
  emitido_en: '2026-06-15T10:00:00Z',
  motivo_anulacion: '',
  anulado_en: null,
  anulado_por: null,
  cuadre_anulacion_id: null,
  pagos: [
    {
      id: 8,
      poliza_id: 70,
      poliza_numero: 'POL-1',
      aseguradora: 'Aseguradora Uno',
      ramo: 'Autos',
      fecha: '2026-06-15',
      valor: '150000.00',
      cuotas: [
        { numero: 1, etiqueta: '1/12', fecha_vencimiento: '2026-06-05', valor: '100000' },
        { numero: 2, etiqueta: '2/12', fecha_vencimiento: '2026-07-05', valor: '50000' },
      ],
    },
  ],
  puede_anular: true,
  ...extra,
});

function Ubicacion() {
  const { pathname, search } = useLocation();
  return <div data-testid="ubicacion">{pathname + search}</div>;
}

function montar(ruta: string, rol = 'Cobros') {
  return render(
    <ConSesion usuario={usuarioDePrueba(rol, ['dashboard', 'cobros'])}>
      <MemoryRouter initialEntries={[ruta]}>
        <Routes>
          <Route path="/cobros/recibos" element={<RecibosCajaPage />} />
          <Route path="/cobros/recibos/:id" element={<ReciboPage />} />
          <Route path="/cobros/cuadres/:id" element={<CuadrePage />} />
        </Routes>
        <Ubicacion />
      </MemoryRouter>
    </ConSesion>,
  );
}

beforeEach(() => {
  vi.mocked(api.listarRecibos).mockReset().mockResolvedValue({
    resultados: [fila(2, { estado: 'anulado', estado_texto: 'Anulado' }), fila(1, { cuadre_id: 4, cuadre_fecha: '2026-06-15' })],
    total: 2,
    pagina: 1,
    tam: 25,
    paginas: 1,
    conteos: { todos: 2, emitido: 1, anulado: 1 },
    sedes: [{ id: 1, nombre: 'Duitama' }],
  });
  vi.mocked(api.obtenerCaja).mockReset().mockResolvedValue(caja());
  vi.mocked(api.listarCuadres).mockReset().mockResolvedValue({ resultados: [cuadre()], total: 1, pagina: 1, tam: 25, paginas: 1 });
  vi.mocked(api.cerrarCaja).mockReset().mockResolvedValue(cuadre());
  vi.mocked(api.obtenerRecibo).mockReset().mockResolvedValue(recibo());
  vi.mocked(api.anularRecibo).mockReset();
  vi.mocked(api.obtenerCuadre).mockReset().mockResolvedValue(cuadre());
});

describe('HU-034 · Recibos y caja', () => {
  it('lista los recibos con estado y cuadre, y los filtros van a la URL', async () => {
    const usuario = userEvent.setup();
    montar('/cobros/recibos');
    const filas = await screen.findAllByTestId('recibo-fila');
    expect(filas).toHaveLength(2);
    expect(within(filas[0]).getByTestId('recibo-estado')).toHaveTextContent('Anulado');
    expect(within(filas[0]).getByTestId('recibo-cuadre')).toHaveTextContent('Por cuadrar');
    expect(within(filas[1]).getByTestId('recibo-cuadre')).toHaveTextContent('15 Jun 2026');
    await usuario.click(screen.getByTestId('chip-recibo-anulado'));
    await waitFor(() => expect(screen.getByTestId('ubicacion')).toHaveTextContent('/cobros/recibos?estado=anulado'));
    expect(vi.mocked(api.listarRecibos).mock.lastCall?.[0].estado).toEqual(['anulado']);
    // HU-047: los dos estados a la vez y la sede con el filtro común.
    await usuario.click(screen.getByTestId('chip-recibo-emitido'));
    await waitFor(() => expect(screen.getByTestId('ubicacion')).toHaveTextContent('estado=anulado&estado=emitido'));
    await elegirEnFiltro(usuario, 'recibos-filtro-sede', ['Duitama']);
    await waitFor(() => expect(screen.getByTestId('ubicacion')).toHaveTextContent('sede=1'));
    expect(screen.getByTestId('filtros-activos')).toHaveTextContent('2 filtros activos');
    await usuario.click(filas[1]);
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('/cobros/recibos/1');
  });

  it('CA-3 · muestra la caja en curso y la cierra con la diferencia en vivo', async () => {
    const usuario = userEvent.setup();
    montar('/cobros/recibos');
    expect(await screen.findByTestId('caja-efectivo-esperado')).toHaveTextContent('$ 150.000');
    expect(screen.getAllByTestId('caja-medio')).toHaveLength(2);
    expect((await screen.findAllByTestId('cuadre-fila'))[0]).toHaveTextContent('Faltante −$ 10.000');

    await usuario.click(screen.getByTestId('btn-cerrar-caja'));
    await usuario.type(screen.getByTestId('cierre-contado'), '140.000');
    expect(screen.getByTestId('cierre-diferencia')).toHaveTextContent('Faltante · −$ 10.000');
    await usuario.type(screen.getByTestId('cierre-observacion'), 'Faltó un billete');
    await usuario.click(screen.getByTestId('btn-confirmar-cierre'));
    await waitFor(() =>
      expect(api.cerrarCaja).toHaveBeenCalledWith({ sede_id: 1, efectivo_contado: '140000', observacion: 'Faltó un billete' }),
    );
    expect(screen.getByTestId('ubicacion')).toHaveTextContent('/cobros/cuadres/4');
  });

  it('CA-3 · un rechazo del cierre se muestra en el campo y se puede cambiar de sede', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.cerrarCaja).mockRejectedValue(
      new ApiError(422, { codigo: 'validacion', mensaje: 'Explica la diferencia', campo: 'observacion' }),
    );
    montar('/cobros/recibos');
    await usuario.click(await screen.findByTestId('btn-cerrar-caja'));
    expect(screen.getByTestId('cierre-diferencia')).toHaveTextContent('—');
    await usuario.type(screen.getByTestId('cierre-contado'), '0');
    await usuario.click(screen.getByTestId('btn-confirmar-cierre'));
    expect(await screen.findByTestId('cierre-observacion-error')).toHaveTextContent('Explica la diferencia');
    await usuario.click(screen.getByRole('button', { name: 'Cancelar' }));
    await usuario.selectOptions(screen.getByTestId('caja-sede-select'), '2');
    await waitFor(() => expect(api.obtenerCaja).toHaveBeenLastCalledWith(2, expect.anything()));
  });

  it('caja cerrada hoy, vacía y con anulaciones pendientes', async () => {
    vi.mocked(api.obtenerCaja).mockResolvedValue(
      caja({
        recibos: [],
        por_medio: [],
        cerrada_hoy_id: 4,
        puede_cerrar: false,
        desde: '2026-06-14',
        anulaciones: [{ ...fila(3, { estado: 'anulado' }), anulado_en: null, motivo_anulacion: 'Cheque devuelto' }],
      }),
    );
    vi.mocked(api.listarCuadres).mockResolvedValue({ resultados: [], total: 0, pagina: 1, tam: 25, paginas: 1 });
    montar('/cobros/recibos');
    expect(await screen.findByTestId('caja-cerrada-hoy')).toBeInTheDocument();
    expect(screen.getByTestId('caja-vacia')).toBeInTheDocument();
    expect(screen.getByTestId('caja-anulacion')).toHaveTextContent('−$ 150.000');
    expect(screen.getByTestId('btn-cerrar-caja')).toBeDisabled();
    expect(screen.getByText('Aún no hay cuadres')).toBeInTheDocument();
  });

  it('sin caja.cuadrar sólo ve el listado', async () => {
    montar('/cobros/recibos', 'Asesor comercial');
    expect(await screen.findAllByTestId('recibo-fila')).toHaveLength(2);
    expect(screen.queryByTestId('caja')).not.toBeInTheDocument();
    expect(api.obtenerCaja).not.toHaveBeenCalled();
  });

  it('listado vacío con filtros y error del listado', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.listarRecibos).mockResolvedValueOnce({
      resultados: [],
      total: 0,
      pagina: 1,
      tam: 25,
      paginas: 1,
      conteos: { todos: 0, emitido: 0, anulado: 0 },
      sedes: [],
    });
    montar('/cobros/recibos?q=zz', 'Asesor comercial');
    expect(await screen.findByTestId('recibos-vacio')).toHaveTextContent('Ningún recibo cumple los filtros');
    vi.mocked(api.listarRecibos).mockRejectedValueOnce(new ApiError(500, { codigo: 'x', mensaje: 'Falló' }));
    await usuario.click(screen.getByRole('button', { name: 'Limpiar filtros' }));
    expect(await screen.findByTestId('recibos-error')).toHaveTextContent('Falló');
  });
});

describe('HU-034 · recibo imprimible', () => {
  it('CA-1 · muestra el recibo con cliente, pólizas, cuotas abonadas, valor y medio, e imprime', async () => {
    const usuario = userEvent.setup();
    const imprimir = vi.spyOn(window, 'print').mockImplementation(() => {});
    montar('/cobros/recibos/1', 'Administrador');
    expect(await screen.findByTestId('recibo-numero')).toHaveTextContent('RC01-000001');
    expect(screen.getByTestId('recibo-cliente')).toHaveTextContent('Constructora Andina SAS');
    expect(screen.getByTestId('recibo-cuotas')).toHaveTextContent('Cuota 1/12 ($ 100.000) · Cuota 2/12 ($ 50.000)');
    expect(screen.getByTestId('recibo-total')).toHaveTextContent('$ 150.000');
    expect(screen.getByTestId('recibo-medio')).toHaveTextContent('Efectivo');
    await usuario.click(screen.getByTestId('btn-imprimir-recibo'));
    expect(imprimir).toHaveBeenCalled();
  });

  it('CA-4 · anula con motivo y muestra la marca ANULADO', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.obtenerRecibo)
      .mockResolvedValueOnce(recibo())
      .mockResolvedValue(
        recibo({ estado: 'anulado', estado_texto: 'Anulado', motivo_anulacion: 'Cheque devuelto', anulado_por: 'Laura Gómez', anulado_en: '2026-06-15T12:00:00Z', puede_anular: false }),
      );
    vi.mocked(api.anularRecibo)
      .mockRejectedValueOnce(new ApiError(422, { codigo: 'validacion', mensaje: 'Escribe el motivo', campo: 'motivo' }))
      .mockResolvedValue(recibo());
    montar('/cobros/recibos/1', 'Administrador');
    await usuario.click(await screen.findByTestId('btn-anular-recibo'));
    await usuario.click(screen.getByTestId('btn-confirmar-anulacion'));
    expect(await screen.findByTestId('anular-motivo-error')).toHaveTextContent('Escribe el motivo');
    await usuario.type(screen.getByTestId('anular-motivo'), 'Cheque devuelto');
    await usuario.click(screen.getByTestId('btn-confirmar-anulacion'));
    expect(await screen.findByTestId('recibo-anulado')).toHaveTextContent('ANULADO el 15/06/2026 por Laura Gómez · Motivo: Cheque devuelto');
    expect(api.anularRecibo).toHaveBeenLastCalledWith(1, 'Cheque devuelto');
    expect(screen.queryByTestId('btn-anular-recibo')).not.toBeInTheDocument();
  });

  it('sin permiso no ofrece anular; un recibo inexistente avisa', async () => {
    vi.mocked(api.obtenerRecibo).mockResolvedValueOnce(recibo({ puede_anular: false, cuadre_id: 4, cuadre_fecha: '2026-06-15' }));
    const { unmount } = montar('/cobros/recibos/1');
    expect(await screen.findByTestId('recibo-cuadre')).toHaveTextContent('Cuadrado en la caja del 15 Jun 2026');
    expect(screen.queryByTestId('btn-anular-recibo')).not.toBeInTheDocument();
    unmount();
    vi.mocked(api.obtenerRecibo).mockRejectedValueOnce(new ApiError(404, { codigo: 'no_encontrado', mensaje: 'No' }));
    montar('/cobros/recibos/77');
    expect(await screen.findByTestId('recibo-no-encontrado')).toBeInTheDocument();
  });
});

describe('HU-034 · cuadre de caja', () => {
  it('CA-3 · muestra los totales, el efectivo, la diferencia y los recibos', async () => {
    montar('/cobros/cuadres/4');
    expect(await screen.findByTestId('cuadre-diferencia')).toHaveTextContent('−$ 10.000');
    expect(screen.getByTestId('cuadre-esperado')).toHaveTextContent('$ 150.000');
    expect(screen.getByTestId('cuadre-observacion')).toHaveTextContent('Faltó un billete');
    const filas = screen.getAllByTestId('cuadre-recibo');
    expect(filas).toHaveLength(3);
    expect(filas[2]).toHaveTextContent('Anulación posterior');
    expect(filas[2]).toHaveTextContent('−$ 150.000');
  });

  it('un cuadre inexistente avisa', async () => {
    vi.mocked(api.obtenerCuadre).mockRejectedValueOnce(new ApiError(404, { codigo: 'no_encontrado', mensaje: 'No' }));
    montar('/cobros/cuadres/9');
    expect(await screen.findByTestId('cuadre-no-encontrado')).toBeInTheDocument();
  });
});

describe('HU-034 · utilidades', () => {
  it('signo, diferencia y filtros en la URL', () => {
    expect(api.pesosConSigno('-10000')).toBe('−$ 10.000');
    expect(api.pesosConSigno(2500)).toBe('$ 2.500');
    expect(api.textoDiferencia('0')).toBe('Cuadra');
    expect(api.textoDiferencia(5)).toBe('Sobrante');
    expect(api.diferenciaDe(null, '10')).toBeNull();
    expect(api.diferenciaDe('abc', '10')).toBeNull();
    expect(api.diferenciaDe('15', '10')).toBe(5);
    const filtros = api.leerFiltrosRecibos(new URLSearchParams('q=RC&estado=nada&sede=x&desde=2026-01-01&hasta=mal&pagina=2'));
    expect(filtros).toEqual({ q: 'RC', estado: [], sede: { valores: [], excluir: false }, desde: '2026-01-01', hasta: '', pagina: 2 });
    expect(
      api.escribirFiltrosRecibos({ ...filtros, estado: ['emitido'], sede: { valores: [3], excluir: false }, hasta: '2026-02-01' }).toString(),
    ).toBe('q=RC&estado=emitido&sede=3&desde=2026-01-01&hasta=2026-02-01&pagina=2');
    expect(api.escribirFiltrosRecibos({ ...filtros, sede: { valores: [3, 4], excluir: true } }).toString()).toContain(
      'sede_excluir=3&sede_excluir=4',
    );
    expect(api.claseDeRecibo('emitido')).toBe('st-vigente');
  });
});
