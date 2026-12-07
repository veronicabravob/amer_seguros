/** HU-050 — pestaña «Riesgos» del detalle de una póliza colectiva. */

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../../api/client';
import * as api from '../../../api/riesgos';
import RiesgosTab from './RiesgosTab';

vi.mock('../../../api/riesgos', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../../api/riesgos')>()),
  listarRiesgos: vi.fn(),
  agregarRiesgo: vi.fn(),
  retirarRiesgo: vi.fn(),
  subirTarjeta: vi.fn(),
  descargarRiesgos: vi.fn(),
}));

const riesgo = (extra: Partial<api.Riesgo> = {}): api.Riesgo => ({
  id: 1,
  poliza_id: 7,
  fecha_ingreso: '2026-12-01',
  placa: 'TST101',
  nombre_asegurado: 'Empleado Ficticio Uno',
  numero_identificacion: '1000000001',
  prima_neta: '500000.00',
  estado: 'Activo',
  fecha_retiro: null,
  observacion_retiro: '',
  registrado_por: 'Laura Gómez',
  retirado_por: null,
  tarjeta: null,
  ...extra,
});

const pagina = (resultados: api.Riesgo[], extra: Partial<api.RiesgosPoliza> = {}): api.RiesgosPoliza => ({
  con_placa: true,
  resultados,
  conteos: { activos: 2, retirados: 1, todos: 3 },
  total_prima_activos: '1200000.00',
  ...extra,
});

function montar(props: Partial<Parameters<typeof RiesgosTab>[0]> = {}) {
  const alCambiar = vi.fn();
  const onRegistrarAnexo = vi.fn();
  render(
    <RiesgosTab
      polizaId={7}
      puedeEditar
      vigente
      fechaInicio="2026-12-01"
      fechaFin="2027-12-01"
      alCambiar={alCambiar}
      onRegistrarAnexo={onRegistrarAnexo}
      {...props}
    />,
  );
  return { alCambiar, onRegistrarAnexo };
}

beforeEach(() => {
  vi.mocked(api.listarRiesgos).mockReset().mockResolvedValue(pagina([riesgo(), riesgo({ id: 2, placa: 'TST102', prima_neta: '700000.00' })]));
  vi.mocked(api.agregarRiesgo).mockReset().mockResolvedValue(riesgo({ id: 3, placa: 'TST104' }));
  vi.mocked(api.retirarRiesgo).mockReset().mockResolvedValue(riesgo({ estado: 'Retirado', fecha_retiro: '2026-12-10' }));
  vi.mocked(api.subirTarjeta).mockReset();
  vi.mocked(api.descargarRiesgos).mockReset().mockResolvedValue('riesgos-COL-1.xlsx');
});

describe('HU-050 · pestaña Riesgos', () => {
  it('CA-6 · lista con chips, conteos, total y búsqueda', async () => {
    const usuario = userEvent.setup();
    montar();

    expect(await screen.findAllByTestId('riesgo-registro')).toHaveLength(2);
    expect(screen.getByTestId('riesgos-chip-activos')).toHaveTextContent('2');
    expect(screen.getByTestId('riesgos-chip-retirados')).toHaveTextContent('1');
    expect(screen.getByTestId('riesgos-total-activos')).toHaveTextContent('$ 1.200.000');
    expect(api.listarRiesgos).toHaveBeenLastCalledWith(7, 'activos', '', expect.anything());

    await usuario.click(screen.getByTestId('riesgos-chip-retirados'));
    await waitFor(() => expect(api.listarRiesgos).toHaveBeenLastCalledWith(7, 'retirados', '', expect.anything()));
    await usuario.type(screen.getByTestId('riesgos-buscador'), 'tst102');
    await waitFor(() => expect(api.listarRiesgos).toHaveBeenLastCalledWith(7, 'retirados', 'tst102', expect.anything()));
  });

  it('CA-7 / CA-9 · agrega un riesgo y sugiere registrar un anexo', async () => {
    const usuario = userEvent.setup();
    const { alCambiar, onRegistrarAnexo } = montar();
    await screen.findAllByTestId('riesgo-registro');

    await usuario.click(screen.getByTestId('btn-nuevo-riesgo'));
    await usuario.type(screen.getByTestId('nuevo-riesgo-placa'), 'tst104');
    await usuario.type(screen.getByTestId('nuevo-riesgo-nombre_asegurado'), 'Empleada Ficticia Cuatro');
    await usuario.type(screen.getByTestId('nuevo-riesgo-numero_identificacion'), '1000000004');
    await usuario.type(screen.getByTestId('nuevo-riesgo-prima_neta'), '900000');
    await usuario.click(screen.getByTestId('btn-guardar-riesgo'));

    await waitFor(() => expect(api.agregarRiesgo).toHaveBeenCalled());
    const [poliza, entrada, conPlaca] = vi.mocked(api.agregarRiesgo).mock.calls[0];
    expect(poliza).toBe(7);
    expect(conPlaca).toBe(true);
    expect(entrada).toMatchObject({ placa: 'tst104', prima_neta: '900000', numero_identificacion: '1000000004' });
    expect(await screen.findByTestId('riesgos-aviso-anexo')).toHaveTextContent('Si este movimiento cambia el valor de la póliza, registra un anexo');
    expect(alCambiar).toHaveBeenCalled();
    await usuario.click(screen.getByTestId('btn-riesgos-registrar-anexo'));
    expect(onRegistrarAnexo).toHaveBeenCalled();
  });

  it('CA-7 · un 422 del API se muestra en su campo', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.agregarRiesgo).mockRejectedValue(
      new ApiError(422, { codigo: 'entrada_invalida', mensaje: 'La placa TST101 ya está activa en esta póliza', campo: 'placa' }),
    );
    montar();
    await screen.findAllByTestId('riesgo-registro');
    await usuario.click(screen.getByTestId('btn-nuevo-riesgo'));
    await usuario.click(screen.getByTestId('btn-guardar-riesgo'));
    expect(await screen.findByTestId('nuevo-riesgo-placa-error')).toHaveTextContent('ya está activa');
  });

  it('CA-8 · retira con fecha y observación', async () => {
    const usuario = userEvent.setup();
    montar();
    const [fila] = await screen.findAllByTestId('btn-retirar-riesgo');
    await usuario.click(fila);
    await usuario.clear(screen.getByTestId('retirar-riesgo-fecha'));
    await usuario.type(screen.getByTestId('retirar-riesgo-fecha'), '2026-12-10');
    await usuario.type(screen.getByTestId('retirar-riesgo-observacion'), 'Vendió el vehículo');
    await usuario.click(screen.getByTestId('btn-confirmar-retiro'));

    await waitFor(() =>
      expect(api.retirarRiesgo).toHaveBeenCalledWith(1, { fecha_retiro: '2026-12-10', observacion: 'Vendió el vehículo' }),
    );
    expect(await screen.findByTestId('riesgos-aviso-anexo')).toHaveTextContent('Se retiró el riesgo TST101');
  });

  it('CA-10 · muestra la tarjeta para descargar o el botón para cargarla', async () => {
    // Sin filtrar por `accept`: así se prueba también el aviso de un formato no permitido.
    const usuario = userEvent.setup({ applyAccept: false });
    vi.mocked(api.listarRiesgos).mockResolvedValue(pagina([riesgo({ tarjeta: { id: 44, nombre: 'tarjeta.pdf' } }), riesgo({ id: 2, placa: 'TST102' })]));
    vi.mocked(api.subirTarjeta).mockResolvedValue({} as never);
    montar();
    expect(await screen.findByTestId('riesgo-tarjeta-descargar')).toHaveAttribute('href', expect.stringContaining('/archivos/44/descarga'));
    const archivos = screen.getAllByTestId('riesgo-tarjeta-archivo');
    await usuario.upload(archivos[1], new File(['%PDF-1.4'], 'tarjeta-102.pdf', { type: 'application/pdf' }));
    await waitFor(() => expect(api.subirTarjeta).toHaveBeenCalledWith(2, expect.any(File)));
    await usuario.upload(archivos[1], new File(['MZ'], 'virus.exe', { type: 'application/octet-stream' }));
    expect(await screen.findByTestId('riesgo-tarjeta-error')).toHaveTextContent('Formato no permitido');
  });

  it('CA-11 · descarga el Excel con el filtro', async () => {
    const usuario = userEvent.setup();
    montar();
    await screen.findAllByTestId('riesgo-registro');
    await usuario.click(screen.getByTestId('riesgos-chip-todos'));
    await usuario.click(screen.getByTestId('btn-descargar-riesgos'));
    await waitFor(() => expect(api.descargarRiesgos).toHaveBeenCalledWith(7, 'todos', ''));
  });

  it('RN-6 · sin edición o en una póliza no vigente no hay movimientos', async () => {
    montar({ puedeEditar: false });
    await screen.findAllByTestId('riesgo-registro');
    expect(screen.queryByTestId('btn-nuevo-riesgo')).not.toBeInTheDocument();
    expect(screen.queryByTestId('btn-retirar-riesgo')).not.toBeInTheDocument();
    expect(screen.queryByTestId('btn-cargar-tarjeta')).not.toBeInTheDocument();
    expect(screen.getByTestId('btn-descargar-riesgos')).toBeInTheDocument();
  });

  it('RN-6 · póliza no vigente: carga la tarjeta pero no agrega ni retira', async () => {
    montar({ vigente: false });
    await screen.findAllByTestId('riesgo-registro');
    expect(screen.getByTestId('riesgos-no-vigente')).toBeInTheDocument();
    expect(screen.queryByTestId('btn-nuevo-riesgo')).not.toBeInTheDocument();
    expect(screen.getAllByTestId('btn-cargar-tarjeta')).toHaveLength(2);
  });

  it('vida colectiva: sin columna de placa', async () => {
    vi.mocked(api.listarRiesgos).mockResolvedValue(pagina([riesgo({ placa: '' })], { con_placa: false }));
    montar();
    await screen.findAllByTestId('riesgo-registro');
    expect(screen.queryByTestId('riesgo-registro-placa')).not.toBeInTheDocument();
  });
});
