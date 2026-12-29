/** HU-014 — asistente de emisión conectado al API (y total de HU-015 en el paso 3). */

import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import * as aseguradoras from '../../api/aseguradoras';
import { ApiError } from '../../api/client';
import * as clientes from '../../api/clientes';
import * as documentos from '../../api/documentos';
import * as emision from '../../api/emision';
import * as polizas from '../../api/polizas';
import * as ramos from '../../api/ramos';
import { ConSesion } from '../../test/sesion';
import { usuarioDePrueba } from '../../test/usuario';
import PolizaCreatePage from './PolizaCreatePage';

// Cada recorrido del asistente tarda de 3 a 5 s en un equipo cargado: más que los 5 s por omisión.
vi.setConfig({ testTimeout: 15000 });

vi.mock('../../api/emision', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/emision')>()),
  listarVendedoresAsignables: vi.fn(),
  obtenerBorrador: vi.fn(),
  guardarBorrador: vi.fn(),
  descartarBorrador: vi.fn(),
  emitirPoliza: vi.fn(),
  validarNumero: vi.fn(),
  obtenerRenovacion: vi.fn(),
  renovarPoliza: vi.fn(),
}));
vi.mock('../../api/documentos', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/documentos')>()),
  documentosRequeridos: vi.fn(),
}));
vi.mock('../../api/polizas', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/polizas')>()),
  liquidarPoliza: vi.fn(),
}));
vi.mock('../../api/aseguradoras', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/aseguradoras')>()),
  listarAseguradoras: vi.fn(),
}));
vi.mock('../../api/ramos', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/ramos')>()),
  listarRamos: vi.fn(),
}));
vi.mock('../../api/clientes', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/clientes')>()),
  listarClientes: vi.fn(),
  obtenerCliente: vi.fn(),
  crearCliente: vi.fn(),
  posiblesDuplicados: vi.fn(),
  validarDocumento: vi.fn(),
}));

const ASEGURADORAS = [
  { id: 1, nombre: 'Allianz Seguros', pct_iva: '19.00', activa: true },
  { id: 2, nombre: 'HDI Seguros', pct_iva: '19.00', activa: true },
] as unknown as aseguradoras.Aseguradora[];

const comision = (aseguradora_id: number) => ({
  aseguradora_id,
  aseguradora_nombre: '',
  aseguradora_pct_iva: '19.00',
  aseguradora_activa: true,
  pct: null,
  gastos_defecto: null,
});

const RAMOS = [
  { id: 10, ramo_principal: 'Autos/Vehículos', subramo: 'Vehículos livianos', comisiones: [comision(1)] },
  { id: 11, ramo_principal: 'Vida', subramo: 'Vida Grupo', comisiones: [comision(2)] },
] as unknown as ramos.Ramo[];

const LIQUIDACION: polizas.LiquidacionCalculada = {
  prima_neta: '1000000.00',
  iva_prima: '190000.00',
  gastos_expedicion: '38000.00',
  iva_gastos: '7220.00',
  pct_iva: '19.00',
  valor_iva: '197220.00',
  prima_total: '1190000.00',
  total_pagar: '1235220.00',
  valor_asegurado: '0.00',
  pct_comision: '20.00',
  valor_comision: '200000.00',
  pct_retencion: '0.00',
  valor_retencion: '0.00',
  pct_retencion_iva: '0.00',
  valor_retencion_iva: '0.00',
  pct_retencion_ica: '0.00',
  valor_retencion_ica: '0.00',
  comision_neta: '200000.00',
  modo: 'neta',
  aplica_iva: true,
  calcular_iva_gastos: true,
  base_comision: 'prima_neta',
};

const CLIENTE = {
  id: 4,
  tipo: 'Empresa',
  nombre: 'Andina Construcciones SAS',
  tipo_documento: 'NIT',
  documento: '800.451.223-2',
  estado: 'Cliente',
};

function Listado() {
  return <div>listado</div>;
}

function montar(ruta = '/polizas/nueva', rol = 'Administrador') {
  return render(
    <ConSesion usuario={usuarioDePrueba(rol)}>
      <MemoryRouter initialEntries={[ruta]}>
        <Routes>
          <Route path="/polizas" element={<Listado />} />
          <Route path="/polizas/nueva" element={<PolizaCreatePage />} />
        </Routes>
      </MemoryRouter>
    </ConSesion>,
  );
}

const sinBorrador = () => new ApiError(404, { codigo: 'no_encontrado', mensaje: 'No existe' });

beforeEach(() => {
  vi.mocked(aseguradoras.listarAseguradoras).mockReset().mockResolvedValue(ASEGURADORAS);
  vi.mocked(ramos.listarRamos).mockReset().mockResolvedValue(RAMOS);
  vi.mocked(emision.listarVendedoresAsignables).mockReset().mockResolvedValue([
    { id: 1, nombre: 'Laura Gómez', sede: 'Duitama' },
    { id: 2, nombre: 'Carlos Rincón', sede: 'Tunja' },
  ]);
  vi.mocked(emision.obtenerBorrador).mockReset().mockRejectedValue(sinBorrador());
  vi.mocked(emision.guardarBorrador).mockReset().mockResolvedValue({ datos: {}, paso: 1, actualizado_en: '' });
  vi.mocked(emision.descartarBorrador).mockReset().mockResolvedValue(undefined);
  vi.mocked(emision.emitirPoliza).mockReset();
  vi.mocked(emision.validarNumero).mockReset().mockResolvedValue({ disponible: true, mensaje: '' });
  vi.mocked(polizas.liquidarPoliza).mockReset().mockResolvedValue(LIQUIDACION);
  vi.mocked(clientes.listarClientes).mockReset().mockResolvedValue({
    resultados: [CLIENTE, { ...CLIENTE, id: 5, nombre: 'Andina Inactiva', estado: 'Inactivo' }],
  } as unknown as clientes.PaginaClientes);
  vi.mocked(clientes.obtenerCliente).mockReset().mockResolvedValue(CLIENTE as unknown as clientes.ClienteFicha);
  // HU-032: por omisión la línea del ramo no exige documentos.
  vi.mocked(documentos.documentosRequeridos).mockReset().mockResolvedValue([]);
});

const paso = () => screen.getByTestId('paso-actual');

async function pasoUno(usuario: ReturnType<typeof userEvent.setup>) {
  await usuario.type(screen.getByTestId('campo-numero'), 'AUT-1');
  await usuario.type(screen.getByTestId('campo-cliente_id'), 'Andina');
  await usuario.click(await screen.findByText('Andina Construcciones SAS'));
  await waitFor(() => expect(screen.getAllByRole('option', { name: 'Allianz Seguros' })).toHaveLength(1));
  await usuario.selectOptions(screen.getByTestId('campo-aseguradora_id'), '1');
  await usuario.selectOptions(screen.getByTestId('campo-ramo_id'), '10');
}

async function pasoDos(usuario: ReturnType<typeof userEvent.setup>) {
  fireEvent.change(screen.getByTestId('campo-fecha_inicio'), { target: { value: '2026-12-01' } });
  fireEvent.change(screen.getByTestId('campo-fecha_fin'), { target: { value: '2027-12-01' } });
  await usuario.type(screen.getByTestId('campo-riesgo'), 'Placa ABC-123');
}

/** HU-051: la fecha de expedición es obligatoria y no se propone. */
function expedicion(valor = '2026-11-30') {
  fireEvent.change(screen.getByTestId('campo-fecha_expedicion'), { target: { value: valor } });
}

describe('HU-014 · asistente de emisión', () => {
  it('CA-1 · paso 1 completo avanza al 2 y marca el 1 como completado', async () => {
    const usuario = userEvent.setup();
    montar();
    await pasoUno(usuario);
    expect(screen.queryByText('Andina Inactiva')).not.toBeInTheDocument();
    await usuario.click(screen.getByTestId('btn-siguiente'));

    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));
    expect(screen.getByTestId('paso-1')).toHaveAttribute('data-estado', 'done');
    expect(emision.validarNumero).toHaveBeenCalledWith('AUT-1', 1);
    // Volver al paso 1 desde el índice conserva los datos.
    await usuario.click(screen.getByTestId('paso-1'));
    expect(screen.getByTestId('campo-numero')).toHaveValue('AUT-1');
    expect(screen.getByTestId('campo-ramo_id')).toHaveValue('10');
  });

  it('CA-2 · sin obligatorios no avanza y señala los faltantes', async () => {
    const usuario = userEvent.setup();
    montar();
    await usuario.click(screen.getByTestId('btn-siguiente'));

    expect(paso()).toHaveTextContent('Paso 1 de 4');
    for (const campo of ['numero', 'cliente_id', 'aseguradora_id', 'ramo_id']) {
      expect(screen.getByTestId(`error-${campo}`)).toHaveTextContent('Este campo es obligatorio');
    }
    await usuario.click(screen.getByTestId('paso-3'));
    expect(paso()).toHaveTextContent('Paso 1 de 4');
    await usuario.type(screen.getByTestId('campo-numero'), 'X');
    expect(screen.queryByTestId('error-numero')).not.toBeInTheDocument();
  });

  it('CA-3 · campos según el tipo de póliza', async () => {
    const usuario = userEvent.setup();
    montar();
    await usuario.click(screen.getByTestId('poliza-tipo-Colectiva'));
    expect(screen.getByLabelText(/Tipo de colectivo/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Número de asegurados/)).toBeInTheDocument();
    await usuario.click(screen.getByTestId('btn-siguiente'));
    expect(screen.getByTestId('error-tipo_colectivo')).toBeInTheDocument();
    await usuario.type(screen.getByTestId('campo-numero_asegurados'), '0');
    await usuario.click(screen.getByTestId('btn-siguiente'));
    expect(screen.getByTestId('error-numero_asegurados')).toHaveTextContent('Debe haber al menos un asegurado');

    await usuario.click(screen.getByTestId('poliza-tipo-Agrupadora'));
    expect(screen.getByLabelText(/Criterio de agrupación/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Nº de pólizas a agrupar/)).toBeInTheDocument();
    expect(screen.queryByLabelText(/Tipo de colectivo/)).not.toBeInTheDocument();
    await usuario.selectOptions(screen.getByTestId('campo-criterio_agrupacion'), 'Por ramo');
    await usuario.type(screen.getByTestId('campo-polizas_a_agrupar'), '6');

    await usuario.click(screen.getByTestId('poliza-tipo-Individual'));
    await pasoUno(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));
    expect(screen.getByLabelText(/Riesgo \(placa/)).toBeInTheDocument();
  });

  it('CA-4 · fecha de fin anterior o igual al inicio', async () => {
    const usuario = userEvent.setup();
    montar();
    await pasoUno(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));

    await usuario.click(screen.getByTestId('btn-siguiente'));
    expect(screen.getByTestId('error-fecha_inicio')).toBeInTheDocument();
    expect(screen.getByTestId('error-riesgo')).toBeInTheDocument();
    fireEvent.change(screen.getByTestId('campo-fecha_inicio'), { target: { value: '2026-12-01' } });
    fireEvent.change(screen.getByTestId('campo-fecha_fin'), { target: { value: '2026-12-01' } });
    await usuario.click(screen.getByTestId('btn-siguiente'));
    expect(screen.getByTestId('error-fecha_fin')).toHaveTextContent('La fecha de fin debe ser posterior al inicio');
    expect(paso()).toHaveTextContent('Paso 2 de 4');
  });

  it('CA-5 · número ya usado en la aseguradora no avanza', async () => {
    vi.mocked(emision.validarNumero).mockResolvedValue({
      disponible: false,
      mensaje: 'Ya existe una póliza con este número en la aseguradora',
    });
    const usuario = userEvent.setup();
    montar();
    await pasoUno(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));

    expect(await screen.findByTestId('error-numero')).toHaveTextContent('Ya existe una póliza');
    expect(paso()).toHaveTextContent('Paso 1 de 4');
  });

  it('CA-5 · si la validación temprana falla por red se deja avanzar', async () => {
    vi.mocked(emision.validarNumero).mockRejectedValue(new ApiError(0, { codigo: 'sin_conexion' }));
    const usuario = userEvent.setup();
    montar();
    await pasoUno(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));
  });

  it('CA-6 · el total estimado sale del backend y se recalcula con la prima', async () => {
    const usuario = userEvent.setup();
    montar();
    await pasoUno(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));
    await pasoDos(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    expect(paso()).toHaveTextContent('Paso 3 de 4');
    expect(screen.getByTestId('total-estimado')).toHaveTextContent('$ 0');

    await usuario.click(screen.getByTestId('btn-siguiente'));
    expect(screen.getByTestId('error-prima_neta')).toHaveTextContent('Este campo es obligatorio');
    await usuario.type(screen.getByTestId('campo-prima_neta'), '1000000');
    expect(screen.getByTestId('campo-prima_neta')).toHaveValue('1.000.000');
    await waitFor(() => expect(screen.getByTestId('total-estimado')).toHaveTextContent('$ 1.235.220'));
    expect(polizas.liquidarPoliza).toHaveBeenLastCalledWith(
      expect.objectContaining({ ramo_id: 10, aseguradora_id: 1, prima: '1000000', modo: 'neta', pct_comision: null }),
      expect.anything(),
    );
    expect(screen.getByTestId('campo-pct_iva')).toHaveValue('19');
    expect(screen.getByTestId('campo-pct_comision')).toHaveValue('20');
    expect(screen.getByTestId('campo-gastos_expedicion')).toHaveValue('38.000');

    // Ajustes de la administradora (RN-4).
    await usuario.clear(screen.getByTestId('campo-pct_comision'));
    await usuario.type(screen.getByTestId('campo-pct_comision'), '15,5');
    await waitFor(() =>
      expect(polizas.liquidarPoliza).toHaveBeenLastCalledWith(
        expect.objectContaining({ pct_comision: '15.5' }),
        expect.anything(),
      ),
    );
  });

  it('CA-6 · un error del cálculo se muestra en su campo y el ramo sin IVA bloquea el %', async () => {
    vi.mocked(polizas.liquidarPoliza).mockResolvedValue({ ...LIQUIDACION, aplica_iva: false, pct_iva: '0.00' });
    const usuario = userEvent.setup();
    montar('/polizas/nueva', 'Asesor comercial');
    await pasoUno(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));
    await pasoDos(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    expect(screen.queryByTestId('poliza-campo-comision')).not.toBeInTheDocument();
    await usuario.type(screen.getByTestId('campo-prima_neta'), '5');
    await waitFor(() => expect(screen.getByTestId('campo-pct_iva')).toBeDisabled());

    vi.mocked(polizas.liquidarPoliza).mockRejectedValue(
      new ApiError(422, { codigo: 'x', mensaje: 'El porcentaje debe estar entre 0 y 100', campo: 'pct_iva' }),
    );
    await usuario.type(screen.getByTestId('campo-gastos_expedicion'), '1');
    expect(await screen.findByTestId('error-pct_iva')).toHaveTextContent('El porcentaje debe estar entre 0 y 100');
  });

  it('CA-7 · confirma, emite y navega al listado', async () => {
    vi.mocked(emision.emitirPoliza).mockResolvedValue({ id: 9 } as polizas.PolizaDetalle);
    const usuario = userEvent.setup();
    montar('/polizas/nueva?cliente=4');
    await waitFor(() => expect(screen.getByTestId('campo-cliente_id')).toHaveValue('Andina Construcciones SAS'));
    await usuario.type(screen.getByTestId('campo-numero'), 'AUT-1');
    await waitFor(() => expect(screen.getAllByRole('option', { name: 'Allianz Seguros' })).toHaveLength(1));
    await usuario.selectOptions(screen.getByTestId('campo-aseguradora_id'), '1');
    await usuario.selectOptions(screen.getByTestId('campo-ramo_id'), '10');
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));
    await pasoDos(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await usuario.type(screen.getByTestId('campo-prima_neta'), '1000000');
    await waitFor(() => expect(screen.getByTestId('total-estimado')).toHaveTextContent('$ 1.235.220'));
    await usuario.click(screen.getByTestId('btn-siguiente'));
    expect(paso()).toHaveTextContent('Paso 4 de 4');

    expect(screen.getByTestId('resumen-cliente')).toHaveTextContent('Andina Construcciones SAS');
    expect(screen.getByTestId('resumen-aseguradora')).toHaveTextContent('Allianz Seguros');
    expect(screen.getByTestId('resumen-total')).toHaveTextContent('$ 1.235.220');
    expect(screen.getByTestId('resumen-comision')).toHaveTextContent('$ 200.000');
    // HU-051: sin valor propuesto; sin ella no se crea la póliza.
    expect(screen.getByTestId('campo-fecha_expedicion')).toHaveValue('');
    await usuario.click(screen.getByTestId('btn-confirmar-poliza'));
    expect(screen.getByTestId('error-fecha_expedicion')).toHaveTextContent('La fecha de expedición es obligatoria');
    expect(emision.emitirPoliza).not.toHaveBeenCalled();
    expedicion();
    await usuario.click(screen.getByTestId('btn-confirmar-poliza'));

    expect(await screen.findByText('listado')).toBeInTheDocument();
    const [formulario] = vi.mocked(emision.emitirPoliza).mock.calls[0];
    expect(formulario).toMatchObject({ numero: 'AUT-1', cliente_id: 4, aseguradora_id: 1, ramo_id: 10, vendedor_id: 1 });
  });

  it('HU-059 · forma de pago, número de cuotas y día de pago en Prima y cobro', async () => {
    const usuario = userEvent.setup();
    montar();
    await pasoUno(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));
    await pasoDos(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    expect(paso()).toHaveTextContent('Paso 3 de 4');
    await usuario.type(screen.getByTestId('campo-prima_neta'), '1000000');
    // Contado (por omisión): ni cuotas ni día.
    expect(screen.getByTestId('campo-forma_pago')).toHaveValue('Contado');
    expect(screen.queryByTestId('campo-dia_pago')).not.toBeInTheDocument();
    await usuario.selectOptions(screen.getByTestId('campo-forma_pago'), 'Financiado');
    expect(screen.getByTestId('campo-periodicidad')).toHaveValue('Mensual');
    await usuario.selectOptions(screen.getByTestId('campo-numero_cuotas'), '10');
    await usuario.type(screen.getByTestId('campo-dia_pago'), '40');
    await usuario.click(screen.getByTestId('btn-siguiente'));
    expect(screen.getByTestId('error-dia_pago')).toHaveTextContent('El día de pago va de 1 a 31');
    expect(paso()).toHaveTextContent('Paso 3 de 4');
    await usuario.clear(screen.getByTestId('campo-dia_pago'));
    await usuario.type(screen.getByTestId('campo-dia_pago'), '16');
    await usuario.click(screen.getByTestId('btn-siguiente'));
    expect(paso()).toHaveTextContent('Paso 4 de 4');
    expect(screen.getByTestId('resumen-plan')).toHaveTextContent('Financiado · Mensual · 10 cuotas · día 16');
  });

  it('CA-7 · un error del API con campo lleva a su paso', async () => {
    vi.mocked(emision.emitirPoliza).mockRejectedValue(
      new ApiError(409, {
        codigo: 'numero_duplicado',
        mensaje: 'Ya existe una póliza con este número en la aseguradora',
        campo: 'numero',
      }),
    );
    const usuario = userEvent.setup();
    montar();
    await pasoUno(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));
    await pasoDos(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await usuario.type(screen.getByTestId('campo-prima_neta'), '1000000');
    await usuario.click(screen.getByTestId('btn-siguiente'));
    expedicion();
    await usuario.click(screen.getByTestId('btn-confirmar-poliza'));

    expect(await screen.findByTestId('error-numero')).toHaveTextContent('Ya existe una póliza');
    expect(paso()).toHaveTextContent('Paso 1 de 4');
  });

  it('CA-7 · un error sin campo se muestra arriba del pie', async () => {
    vi.mocked(emision.emitirPoliza).mockRejectedValue(new ApiError(500, { codigo: 'x', mensaje: 'Falla del servidor' }));
    const usuario = userEvent.setup();
    montar();
    await pasoUno(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));
    await pasoDos(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await usuario.type(screen.getByTestId('campo-prima_neta'), '1000000');
    await usuario.click(screen.getByTestId('btn-siguiente'));
    // HU-051 (ajuste 06-dic): una expedición posterior al inicio no detiene la confirmación.
    fireEvent.change(screen.getByTestId('campo-fecha_expedicion'), { target: { value: '2026-12-05' } });
    await usuario.click(screen.getByTestId('btn-confirmar-poliza'));
    expect(screen.queryByTestId('error-fecha_expedicion')).not.toBeInTheDocument();

    expect(await screen.findByTestId('poliza-error-general')).toHaveTextContent('Falla del servidor');
  });

  it('CA-8 · autoguarda el borrador y lo ofrece al volver', async () => {
    const usuario = userEvent.setup();
    const { unmount } = montar();
    await usuario.type(screen.getByTestId('campo-numero'), 'AUT-7');
    await waitFor(() => expect(screen.getByTestId('borrador-estado')).toHaveTextContent('Borrador guardado'), {
      timeout: 3000,
    });
    expect(emision.guardarBorrador).toHaveBeenLastCalledWith(expect.objectContaining({ numero: 'AUT-7' }), 1);
    unmount();

    vi.mocked(emision.obtenerBorrador).mockResolvedValue({
      datos: { numero: 'AUT-7', riesgo: 'Bodega', fecha_inicio: '2026-12-01', clave_vieja: 1 } as never,
      paso: 2,
      actualizado_en: '',
    });
    vi.mocked(emision.guardarBorrador).mockClear();
    montar();
    expect(await screen.findByTestId('borrador-aviso')).toHaveTextContent('AUT-7');
    await usuario.type(screen.getByTestId('campo-numero'), 'X');
    await new Promise((r) => setTimeout(r, 1200));
    // Mientras no se decide, no se pisa el borrador.
    expect(emision.guardarBorrador).not.toHaveBeenCalled();
    await usuario.click(screen.getByTestId('btn-retomar-borrador'));

    expect(paso()).toHaveTextContent('Paso 2 de 4');
    expect(screen.getByTestId('campo-riesgo')).toHaveValue('Bodega');
    expect(screen.queryByTestId('borrador-aviso')).not.toBeInTheDocument();
  });

  it('CA-8 · descartar el borrador', async () => {
    vi.mocked(emision.obtenerBorrador).mockResolvedValue({ datos: {}, paso: 9, actualizado_en: '' });
    const usuario = userEvent.setup();
    montar();
    await usuario.click(await screen.findByTestId('btn-descartar-borrador'));

    expect(emision.descartarBorrador).toHaveBeenCalled();
    expect(screen.queryByTestId('borrador-aviso')).not.toBeInTheDocument();
    expect(paso()).toHaveTextContent('Paso 1 de 4');
  });

  it('un cliente inactivo en ?cliente= no se preselecciona', async () => {
    vi.mocked(clientes.obtenerCliente).mockResolvedValue({ ...CLIENTE, estado: 'Inactivo' } as unknown as clientes.ClienteFicha);
    montar('/polizas/nueva?cliente=4');
    await waitFor(() => expect(clientes.obtenerCliente).toHaveBeenCalled());
    expect(screen.getByTestId('campo-cliente_id')).toHaveValue('');
  });

  it('el Asesor comercial sólo se asigna a sí mismo', async () => {
    vi.mocked(emision.listarVendedoresAsignables).mockResolvedValue([{ id: 2, nombre: 'Carlos Rincón', sede: null }]);
    const usuario = userEvent.setup();
    montar('/polizas/nueva', 'Asesor comercial');
    await pasoUno(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));
    await pasoDos(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await usuario.type(screen.getByTestId('campo-prima_neta'), '1000000');
    await usuario.click(screen.getByTestId('btn-siguiente'));
    expect(screen.getByTestId('campo-vendedor_id')).toBeDisabled();
    expect(screen.getByTestId('resumen-vendedor')).toHaveTextContent('Carlos Rincón');
    expect(screen.queryByTestId('resumen-comision')).not.toBeInTheDocument();
  });

  it.each([
    ['Asesor comercial', 'Tu cuenta no está enlazada a un vendedor. Pide al Administrador que la enlace en Configuración › Usuarios.'],
    ['Administrador', 'No hay vendedores activos. Créalos en Configuración › Vendedores.'],
  ])('HU-041 · sin vendedor que asignar, el %s ve un mensaje claro', async (perfil, mensaje) => {
    vi.mocked(emision.listarVendedoresAsignables).mockResolvedValue([]);
    const usuario = userEvent.setup();
    montar('/polizas/nueva', perfil);
    await pasoUno(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));
    await pasoDos(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await usuario.type(screen.getByTestId('campo-prima_neta'), '1000000');
    await usuario.click(screen.getByTestId('btn-siguiente'));
    expect(await screen.findByTestId('vendedor-sin-enlace')).toHaveTextContent(mensaje);
    expect(screen.queryByTestId('campo-vendedor_id')).not.toBeInTheDocument();
  });
});

describe('api/emision', () => {
  it('validarPaso, cuerpoDeEmision y formularioDeBorrador', () => {
    const f = { ...emision.formularioVacio(), tipo: 'Colectiva' as const, numero_asegurados: '3', tipo_colectivo: 'Empleados' };
    expect(emision.validarPaso(4, { ...f, vendedor_id: null })).toEqual({
      vendedor_id: 'Este campo es obligatorio',
      fecha_expedicion: 'La fecha de expedición es obligatoria',
    });
    // HU-051: obligatoria; desde el ajuste del 06-dic, libre frente al inicio.
    expect(emision.validarPaso(4, { ...f, vendedor_id: 1, fecha_expedicion: '2026-01-01', fecha_inicio: '2026-01-01' })).toEqual({});
    expect(emision.validarPaso(4, { ...f, vendedor_id: 1, fecha_expedicion: '2026-12-05', fecha_inicio: '2026-11-30' })).toEqual({});
    expect(emision.validarPaso(3, { ...f, prima_neta: '0' })).toEqual({ prima_neta: 'La prima debe ser mayor que cero' });
    expect(emision.validarPaso(2, { ...f, fecha_inicio: '2026-01-01', fecha_fin: '2027-01-01' })).toEqual({});
    const cuerpo = emision.cuerpoDeEmision({ ...f, pct_iva: ' 19,5 ', polizas_a_agrupar: '4', valor_asegurado: '' });
    expect(cuerpo).toMatchObject({ numero_asegurados: 3, tipo_colectivo: 'Empleados', polizas_a_agrupar: null, pct_iva: '19.5', valor_asegurado: null });
    const agrupadora = emision.cuerpoDeEmision({ ...f, tipo: 'Agrupadora', criterio_agrupacion: 'Por ramo', polizas_a_agrupar: '' });
    expect(agrupadora).toMatchObject({ criterio_agrupacion: 'Por ramo', polizas_a_agrupar: null, tipo_colectivo: null });
    expect(emision.formularioDeBorrador({ numero: 'A', cliente_id: 3, renovable: 'x' as never }).cliente_id).toBe(3);
    expect(emision.formularioDeBorrador({ renovable: 'x' as never }).renovable).toBe(true);
    expect(emision.hoyIso(new Date(2026, 0, 5))).toBe('2026-01-05');
  });

  it('llamadas al API', async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => ({}) } as Response);
    vi.stubGlobal('fetch', fetchMock);
    const real = await vi.importActual<typeof import('../../api/emision')>('../../api/emision');
    await real.emitirPoliza(real.formularioVacio());
    await real.validarNumero('A 1', 3);
    await real.listarVendedoresAsignables();
    await real.obtenerBorrador();
    await real.guardarBorrador(real.formularioVacio(), 2);
    fetchMock.mockResolvedValueOnce({ ok: true, status: 204, json: async () => null } as Response);
    await real.descartarBorrador();
    const rutas = fetchMock.mock.calls.map(([url, init]) => `${(init as RequestInit).method} ${url}`);
    expect(rutas).toEqual([
      'POST /api/polizas/con-documentos',
      'GET /api/polizas/validar-numero?num=A+1&aseguradora=3',
      'GET /api/polizas/vendedores',
      'GET /api/polizas/borrador',
      'POST /api/polizas/borrador',
      'DELETE /api/polizas/borrador',
    ]);
    vi.unstubAllGlobals();
  });
});


describe('HU-016 · asistente en modo renovación', () => {
  const PROPUESTA: emision.PropuestaRenovacion = {
    poliza_id: 7,
    numero: 'AUT-2026',
    disponible: true,
    motivo: '',
    datos: {
      tipo: 'Individual',
      cliente_id: 4,
      cliente_nombre: 'Andina Construcciones SAS',
      periodicidad: 'Trimestral',
      aseguradora_id: 1,
      ramo_id: 10,
      riesgo: 'Placa ABC-123',
      tipo_colectivo: '',
      numero_asegurados: null,
      criterio_agrupacion: '',
      polizas_a_agrupar: null,
      fecha_inicio: '2026-12-11',
      fecha_fin: '2027-12-11',
      renovable: true,
      prima_neta: '1000000.00',
      valor_asegurado: '0.00',
      vendedor_id: 2,
    },
  };

  function montarRenovacion(rol = 'Asesor comercial') {
    return render(
      <ConSesion usuario={usuarioDePrueba(rol)}>
        <MemoryRouter initialEntries={['/polizas/7/renovar']}>
          <Routes>
            <Route path="/polizas/:id/renovar" element={<PolizaCreatePage />} />
            <Route path="/polizas/:id" element={<div>detalle nuevo</div>} />
          </Routes>
        </MemoryRouter>
      </ConSesion>,
    );
  }

  beforeEach(() => {
    vi.mocked(emision.obtenerRenovacion).mockReset().mockResolvedValue(PROPUESTA);
    vi.mocked(emision.renovarPoliza).mockReset().mockResolvedValue({ id: 31 } as polizas.PolizaDetalle);
  });

  it('CA-1 · precarga los datos heredados y la vigencia siguiente, sin borrador', async () => {
    montarRenovacion();

    expect(await screen.findByTestId('renovacion-origen')).toHaveTextContent('AUT-2026');
    expect(screen.getByText('Renovar póliza AUT-2026')).toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId('campo-cliente_id')).toHaveValue('Andina Construcciones SAS'));
    expect(screen.getByTestId('campo-numero')).toHaveValue('');
    await waitFor(() => expect(screen.getByTestId('campo-ramo_id')).toHaveValue('10'));
    expect(emision.obtenerBorrador).not.toHaveBeenCalled();
    await userEvent.click(screen.getByTestId('paso-2'));
    expect(screen.getByTestId('campo-fecha_inicio')).toHaveValue('2026-12-11');
    expect(screen.getByTestId('campo-riesgo')).toHaveValue('Placa ABC-123');
  });

  it('CA-2 · confirma la renovación y abre el detalle de la nueva', async () => {
    const usuario = userEvent.setup();
    montarRenovacion();
    await screen.findByTestId('renovacion-origen');
    await usuario.type(screen.getByTestId('campo-numero'), 'AUT-2027');
    await usuario.click(screen.getByTestId('paso-4'));
    expedicion('2026-12-11');
    await usuario.click(screen.getByTestId('btn-confirmar-poliza'));

    expect(await screen.findByText('detalle nuevo')).toBeInTheDocument();
    const [id, formulario] = vi.mocked(emision.renovarPoliza).mock.calls[0];
    expect(id).toBe(7);
    expect(formulario).toMatchObject({ numero: 'AUT-2027', cliente_id: 4, prima_neta: '1000000', vendedor_id: 2 });
    expect(emision.emitirPoliza).not.toHaveBeenCalled();
    expect(emision.guardarBorrador).not.toHaveBeenCalled();
  });

  it('CA-4 · una póliza no renovable muestra el motivo', async () => {
    vi.mocked(emision.obtenerRenovacion).mockResolvedValue({
      ...PROPUESTA,
      disponible: false,
      motivo: 'La póliza está marcada como no renovable',
    });
    montarRenovacion();

    expect(await screen.findByTestId('poliza-no-renovable')).toHaveTextContent('marcada como no renovable');
  });

  it('sin permiso sobre la póliza muestra el error del API', async () => {
    vi.mocked(emision.obtenerRenovacion).mockRejectedValue(new ApiError(403, { mensaje: 'No tienes permiso' }));
    montarRenovacion();

    expect(await screen.findByTestId('poliza-no-renovable')).toHaveTextContent('No tienes permiso');
  });

  it('formularioDeRenovacion convierte los pesos y vacíos', () => {
    const f = emision.formularioDeRenovacion({
      ...PROPUESTA,
      datos: { ...PROPUESTA.datos, numero_asegurados: 12, polizas_a_agrupar: 3, valor_asegurado: '40000000.00' },
    });
    expect(f).toMatchObject({ numero: '', numero_asegurados: '12', polizas_a_agrupar: '3', valor_asegurado: '40000000' });
  });
});


describe('HU-032 · documentos obligatorios en el paso 4', () => {
  const TRES: documentos.DocumentoRequerido[] = [
    { tipo: 'poliza', etiqueta: 'Póliza', origen: 'cargar' },
    { tipo: 'tarjeta_propiedad', etiqueta: 'Tarjeta de propiedad', origen: 'cargar' },
    { tipo: 'cedula', etiqueta: 'Cédula', origen: 'cargar' },
  ];
  const pdf = (nombre: string) => new File(['%PDF-1.4'], nombre, { type: 'application/pdf' });

  async function hastaElPasoCuatro(usuario: ReturnType<typeof userEvent.setup>) {
    montar();
    await pasoUno(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));
    await pasoDos(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await usuario.type(screen.getByTestId('campo-prima_neta'), '1000000');
    await usuario.click(screen.getByTestId('btn-siguiente'));
    expect(paso()).toHaveTextContent('Paso 4 de 4');
    expedicion();
  }

  it('sin los documentos no guarda y marca cada uno', async () => {
    vi.mocked(documentos.documentosRequeridos).mockResolvedValue(TRES);
    const usuario = userEvent.setup();
    await hastaElPasoCuatro(usuario);

    expect(await screen.findByTestId('documentos-obligatorios')).toHaveTextContent('El ramo Autos/Vehículos exige');
    expect(documentos.documentosRequeridos).toHaveBeenLastCalledWith(
      { ramo: 10, cliente: 4, origen: null, tipo: 'Individual' },
      expect.anything(),
    );
    await usuario.click(screen.getByTestId('btn-confirmar-poliza'));

    expect(emision.emitirPoliza).not.toHaveBeenCalled();
    expect(screen.getByTestId('error-documento_poliza')).toHaveTextContent('Carga póliza: es obligatorio');
    expect(screen.getByTestId('error-documento_tarjeta_propiedad')).toBeInTheDocument();
    expect(screen.getByTestId('error-documento_cedula')).toBeInTheDocument();
    expect(paso()).toHaveTextContent('Paso 4 de 4');
  });

  it('con los documentos emite y los envía con la póliza', async () => {
    vi.mocked(documentos.documentosRequeridos).mockResolvedValue(TRES);
    vi.mocked(emision.emitirPoliza).mockResolvedValue({ id: 9 } as polizas.PolizaDetalle);
    const usuario = userEvent.setup();
    await hastaElPasoCuatro(usuario);
    await screen.findByTestId('documentos-obligatorios');

    await usuario.upload(screen.getByTestId('documento-poliza-archivo'), pdf('caratula.pdf'));
    await usuario.upload(screen.getByTestId('documento-tarjeta_propiedad-archivo'), pdf('tarjeta.pdf'));
    await usuario.upload(screen.getByTestId('documento-cedula-archivo'), pdf('cedula.pdf'));
    expect(screen.getByTestId('documento-tarjeta_propiedad-nombre')).toHaveTextContent('tarjeta.pdf');
    await usuario.click(screen.getByTestId('btn-confirmar-poliza'));

    expect(await screen.findByText('listado')).toBeInTheDocument();
    const [, archivos] = vi.mocked(emision.emitirPoliza).mock.calls[0];
    expect(Object.keys(archivos ?? {})).toEqual(['poliza', 'tarjeta_propiedad', 'cedula']);
    expect(archivos?.cedula?.name).toBe('cedula.pdf');
  });

  it('un formato no permitido se rechaza al elegirlo y se puede quitar el archivo', async () => {
    vi.mocked(documentos.documentosRequeridos).mockResolvedValue(TRES);
    const usuario = userEvent.setup({ applyAccept: false });
    await hastaElPasoCuatro(usuario);
    await screen.findByTestId('documentos-obligatorios');

    await usuario.upload(screen.getByTestId('documento-poliza-archivo'), new File(['MZ'], 'virus.exe'));
    expect(screen.getByTestId('error-documento_poliza')).toHaveTextContent('Formato no permitido');
    expect(screen.queryByTestId('documento-poliza-nombre')).toBeNull();

    await usuario.upload(screen.getByTestId('documento-poliza-archivo'), pdf('caratula.pdf'));
    expect(screen.queryByTestId('error-documento_poliza')).toBeNull();
    await usuario.click(screen.getByTestId('documento-poliza-quitar'));
    expect(screen.queryByTestId('documento-poliza-nombre')).toBeNull();
  });

  it('la cédula de la ficha del cliente no se pide', async () => {
    vi.mocked(documentos.documentosRequeridos).mockResolvedValue([
      TRES[0],
      TRES[1],
      { ...TRES[2], origen: 'cliente' },
    ]);
    vi.mocked(emision.emitirPoliza).mockResolvedValue({ id: 9 } as polizas.PolizaDetalle);
    const usuario = userEvent.setup();
    await hastaElPasoCuatro(usuario);

    expect(await screen.findByTestId('documento-cedula-cumplido')).toHaveTextContent('Ya está en la ficha del cliente');
    expect(screen.queryByTestId('documento-cedula-cargar')).toBeNull();
    await usuario.upload(screen.getByTestId('documento-poliza-archivo'), pdf('caratula.pdf'));
    await usuario.upload(screen.getByTestId('documento-tarjeta_propiedad-archivo'), pdf('tarjeta.pdf'));
    await usuario.click(screen.getByTestId('btn-confirmar-poliza'));

    expect(await screen.findByText('listado')).toBeInTheDocument();
    const [, archivos] = vi.mocked(emision.emitirPoliza).mock.calls[0];
    expect(Object.keys(archivos ?? {})).toEqual(['poliza', 'tarjeta_propiedad']);
  });

  it('un 422 del API en un documento se muestra en su fila', async () => {
    vi.mocked(documentos.documentosRequeridos).mockResolvedValue([TRES[0]]);
    vi.mocked(emision.emitirPoliza).mockRejectedValue(
      new ApiError(422, {
        codigo: 'entrada_invalida',
        mensaje: 'El contenido del archivo no corresponde a un PDF válido',
        campo: 'documento_poliza',
      }),
    );
    const usuario = userEvent.setup();
    await hastaElPasoCuatro(usuario);
    await screen.findByTestId('documentos-obligatorios');
    await usuario.upload(screen.getByTestId('documento-poliza-archivo'), pdf('caratula.pdf'));
    await usuario.click(screen.getByTestId('btn-confirmar-poliza'));

    expect(await screen.findByTestId('error-documento_poliza')).toHaveTextContent('no corresponde a un PDF');
    expect(paso()).toHaveTextContent('Paso 4 de 4');
  });

  it('si no se pudieron consultar los documentos no guarda', async () => {
    vi.mocked(documentos.documentosRequeridos).mockRejectedValue(new ApiError(500, { mensaje: 'Falla' }));
    const usuario = userEvent.setup();
    await hastaElPasoCuatro(usuario);

    expect(await screen.findByTestId('documentos-error')).toHaveTextContent('Falla');
    await usuario.click(screen.getByTestId('btn-confirmar-poliza'));
    expect(emision.emitirPoliza).not.toHaveBeenCalled();
    expect(screen.getByTestId('poliza-error-general')).toHaveTextContent('Revisa los documentos obligatorios');
  });

  it('en la renovación la tarjeta y la cédula se toman de la póliza anterior', async () => {
    vi.mocked(documentos.documentosRequeridos).mockResolvedValue([
      TRES[0],
      { ...TRES[1], origen: 'poliza_anterior' },
      { ...TRES[2], origen: 'poliza_anterior' },
    ]);
    vi.mocked(emision.obtenerRenovacion).mockReset().mockResolvedValue({
      poliza_id: 7,
      numero: 'AUT-2026',
      disponible: true,
      motivo: '',
      datos: {
        tipo: 'Individual',
        cliente_id: 4,
        cliente_nombre: 'Andina Construcciones SAS',
        periodicidad: 'Trimestral',
        aseguradora_id: 1,
        ramo_id: 10,
        riesgo: 'Placa ABC-123',
        tipo_colectivo: '',
        numero_asegurados: null,
        criterio_agrupacion: '',
        polizas_a_agrupar: null,
        fecha_inicio: '2026-12-11',
        fecha_fin: '2027-12-11',
        renovable: true,
        prima_neta: '1000000.00',
        valor_asegurado: '0.00',
        vendedor_id: 2,
      },
    });
    vi.mocked(emision.renovarPoliza).mockReset().mockResolvedValue({ id: 31 } as polizas.PolizaDetalle);
    const usuario = userEvent.setup();
    render(
      <ConSesion usuario={usuarioDePrueba('Administrador')}>
        <MemoryRouter initialEntries={['/polizas/7/renovar']}>
          <Routes>
            <Route path="/polizas/:id/renovar" element={<PolizaCreatePage />} />
            <Route path="/polizas/:id" element={<div>detalle nuevo</div>} />
          </Routes>
        </MemoryRouter>
      </ConSesion>,
    );
    await screen.findByTestId('renovacion-origen');
    await usuario.type(screen.getByTestId('campo-numero'), 'AUT-2027');
    await usuario.click(screen.getByTestId('paso-4'));
    expedicion('2026-12-11');

    expect(await screen.findByTestId('documento-tarjeta_propiedad-cumplido')).toHaveTextContent(
      'Se toma de la póliza anterior',
    );
    expect(documentos.documentosRequeridos).toHaveBeenLastCalledWith(
      { ramo: 10, cliente: 4, origen: 7, tipo: 'Individual' },
      expect.anything(),
    );
    await usuario.upload(screen.getByTestId('documento-poliza-archivo'), pdf('poliza-2027.pdf'));
    await usuario.click(screen.getByTestId('btn-confirmar-poliza'));

    expect(await screen.findByText('detalle nuevo')).toBeInTheDocument();
    const [, , archivos] = vi.mocked(emision.renovarPoliza).mock.calls[0];
    expect(Object.keys(archivos ?? {})).toEqual(['poliza']);
  });

  it('el multipart lleva los datos en JSON y cada archivo en documento_<tipo>', async () => {
    const real = await vi.importActual<typeof import('../../api/emision')>('../../api/emision');
    const formulario = real.formularioConDocumentos(
      { ...real.formularioVacio(), numero: ' AUT-9 ' },
      { poliza: pdf('caratula.pdf'), cedula: null },
    );
    expect(JSON.parse(formulario.get('datos') as string)).toMatchObject({ numero: 'AUT-9' });
    expect((formulario.get('documento_poliza') as File).name).toBe('caratula.pdf');
    expect(formulario.has('documento_cedula')).toBe(false);
  });
});

describe('HU-044 · contrato, número único, cliente nuevo y observaciones', () => {
  const pdf = (nombre: string) => new File(['%PDF-1.4'], nombre, { type: 'application/pdf' });

  beforeEach(() => {
    vi.mocked(clientes.crearCliente).mockReset();
    vi.mocked(clientes.posiblesDuplicados).mockReset().mockResolvedValue([]);
    vi.mocked(clientes.validarDocumento)
      .mockReset()
      .mockImplementation(async (_tipo, documento) => ({ disponible: true, documento, mensaje: '' }));
  });

  async function hastaElPasoCuatro(usuario: ReturnType<typeof userEvent.setup>, observacion = '') {
    montar();
    await pasoUno(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));
    await pasoDos(usuario);
    if (observacion) await usuario.type(screen.getByTestId('campo-observaciones'), observacion);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await usuario.type(screen.getByTestId('campo-prima_neta'), '1000000');
    await usuario.click(screen.getByTestId('btn-siguiente'));
    expect(paso()).toHaveTextContent('Paso 4 de 4');
    expedicion();
  }

  it('D2 · un número de la misma aseguradora avisa, enlaza a la póliza y no deja avanzar', async () => {
    vi.mocked(emision.validarNumero).mockResolvedValue({
      disponible: false,
      mensaje: 'Ya existe la póliza Nº AUT-1 (HDI Seguros, Cliente Ficticio)',
      poliza: { id: 31, numero: 'AUT-1', aseguradora: 'HDI Seguros', cliente: 'Cliente Ficticio' },
      misma_aseguradora: true,
    });
    const usuario = userEvent.setup();
    montar();
    await pasoUno(usuario);

    const aviso = await screen.findByTestId('numero-existente');
    expect(aviso).toHaveTextContent('Ya existe la póliza Nº AUT-1 (HDI Seguros, Cliente Ficticio)');
    const enlace = screen.getByTestId('link-poliza-existente');
    expect(enlace).toHaveAttribute('href', '/polizas/31?tab=archivos');
    expect(enlace).toHaveTextContent('Ir a la póliza para subir los anexos');
    expect(aviso).toHaveAttribute('data-bloquea', 'si');
    // Se vuelve a consultar con la aseguradora elegida.
    expect(emision.validarNumero).toHaveBeenCalledWith('AUT-1', 1, expect.anything());
    await usuario.click(screen.getByTestId('btn-siguiente'));
    expect(paso()).toHaveTextContent('Paso 1 de 4');

    // Al cambiar el número por uno libre, el aviso desaparece.
    vi.mocked(emision.validarNumero).mockResolvedValue({ disponible: true, mensaje: '', poliza: null });
    await usuario.type(screen.getByTestId('campo-numero'), '-B');
    await waitFor(() => expect(screen.queryByTestId('numero-existente')).not.toBeInTheDocument());
  });

  it('D2 · en otra aseguradora sólo advierte y deja avanzar', async () => {
    vi.mocked(emision.validarNumero).mockResolvedValue({
      disponible: true,
      mensaje: 'Ya existe la póliza Nº AUT-1 (HDI Seguros, Cliente Ficticio) en otra aseguradora',
      poliza: { id: 31, numero: 'AUT-1', aseguradora: 'HDI Seguros', cliente: 'Cliente Ficticio' },
      misma_aseguradora: false,
    });
    const usuario = userEvent.setup();
    montar();
    await pasoUno(usuario);

    const aviso = await screen.findByTestId('numero-existente');
    expect(aviso).toHaveTextContent('en otra aseguradora');
    expect(aviso).toHaveAttribute('data-bloquea', 'no');
    expect(screen.getByTestId('link-poliza-existente')).toHaveAttribute('href', '/polizas/31?tab=archivos');
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));
  });

  it('D3 · crea el cliente desde el asistente y lo deja como tomador', async () => {
    vi.mocked(clientes.listarClientes).mockResolvedValue({ resultados: [] } as unknown as clientes.PaginaClientes);
    vi.mocked(clientes.crearCliente).mockResolvedValue({ id: 77, nombre: 'Ana Ficticia Ruiz' } as clientes.ClienteApi);
    const usuario = userEvent.setup();
    montar();
    await usuario.type(screen.getByTestId('campo-cliente_id'), 'Ana Ficticia');
    await usuario.click(screen.getByTestId('btn-crear-cliente-rapido'));

    expect(screen.getByTestId('rapido-nombres')).toHaveValue('Ana Ficticia');
    await usuario.click(screen.getByTestId('btn-guardar-cliente-rapido'));
    expect(screen.getByTestId('rapido-error-documento')).toHaveTextContent('Este campo es obligatorio');
    expect(clientes.crearCliente).not.toHaveBeenCalled();

    await usuario.clear(screen.getByTestId('rapido-nombres'));
    await usuario.type(screen.getByTestId('rapido-nombres'), 'Ana');
    await usuario.type(screen.getByTestId('rapido-apellidos'), 'Ficticia Ruiz');
    await usuario.type(screen.getByTestId('rapido-documento'), '1012345678');
    await usuario.type(screen.getByTestId('rapido-telefono'), '3001234567');
    await usuario.type(screen.getByTestId('rapido-ciudad'), 'Tunja');
    await usuario.click(screen.getByTestId('btn-guardar-cliente-rapido'));

    await waitFor(() => expect(screen.queryByTestId('cliente-rapido')).not.toBeInTheDocument());
    expect(screen.getByTestId('campo-cliente_id')).toHaveValue('Ana Ficticia Ruiz');
    expect(screen.queryByTestId('btn-crear-cliente-rapido')).not.toBeInTheDocument();
    const [tipo, valores] = vi.mocked(clientes.crearCliente).mock.calls[0];
    expect(tipo).toBe('Persona');
    expect(valores).toMatchObject({
      nombres: 'Ana',
      apellidos: 'Ficticia Ruiz',
      documento: '1012345678',
      telefono: '3001234567',
      ciudad: 'Tunja',
    });
  });

  it('D3 · el diálogo avisa de un posible duplicado y permite usarlo', async () => {
    vi.mocked(clientes.posiblesDuplicados).mockResolvedValue([
      {
        id: 12,
        nombre: 'Ana Ficticia Ruiz',
        tipo: 'Persona',
        tipo_documento: 'C.C.',
        documento: '',
        telefono: '3001234567',
        correo: '',
        estado: 'Prospecto',
        motivos: ['Mismo nombre', 'Mismo teléfono'],
      },
    ]);
    const usuario = userEvent.setup();
    montar();
    await usuario.click(screen.getByTestId('btn-crear-cliente-rapido'));
    await usuario.type(screen.getByTestId('rapido-nombres'), 'Ana');
    await usuario.type(screen.getByTestId('rapido-apellidos'), 'Ficticia Ruiz');
    await usuario.tab();

    expect(await screen.findByTestId('cliente-posibles-duplicados')).toHaveTextContent(
      'Este cliente podría estar ya registrado',
    );
    expect(screen.getByTestId('cliente-duplicado')).toHaveTextContent('Mismo nombre, Mismo teléfono');
    await usuario.click(screen.getByTestId('btn-usar-duplicado'));

    expect(screen.queryByTestId('cliente-rapido')).not.toBeInTheDocument();
    expect(screen.getByTestId('campo-cliente_id')).toHaveValue('Ana Ficticia Ruiz');
    expect(clientes.crearCliente).not.toHaveBeenCalled();
  });

  it('D3 · un error del API se muestra en su campo y la empresa pide razón social', async () => {
    vi.mocked(clientes.crearCliente).mockRejectedValue(
      new ApiError(409, {
        codigo: 'documento_duplicado',
        mensaje: 'Ya existe un cliente con este documento',
        campo: 'documento',
      }),
    );
    const usuario = userEvent.setup();
    montar();
    await usuario.type(screen.getByTestId('campo-cliente_id'), '900123');
    await usuario.click(screen.getByTestId('btn-crear-cliente-rapido'));
    expect(screen.getByTestId('rapido-documento')).toHaveValue('900123');
    await usuario.click(screen.getByTestId('rapido-tipo-Empresa'));
    expect(screen.getByTestId('rapido-tipo_documento')).toHaveValue('NIT');
    expect(screen.queryByTestId('rapido-nombres')).not.toBeInTheDocument();
    await usuario.type(screen.getByTestId('rapido-razon_social'), 'Ficticia Obras SAS');
    await usuario.type(screen.getByTestId('rapido-telefono'), '6087654321');
    await usuario.click(screen.getByTestId('btn-guardar-cliente-rapido'));

    expect(await screen.findByTestId('rapido-error-documento')).toHaveTextContent(
      'Ya existe un cliente con este documento',
    );
    expect(screen.getByTestId('cliente-rapido')).toBeInTheDocument();
  });

  it('D3 · sin clientes.crear no se ofrece crear el cliente', async () => {
    // HU-049: hoy todo perfil que emite crea clientes; se simula uno sin `clientes.crear`.
    render(
      <ConSesion usuario={usuarioDePrueba('Cobros', undefined, ['polizas.ver', 'polizas.crear'])}>
        <MemoryRouter initialEntries={['/polizas/nueva']}>
          <Routes>
            <Route path="/polizas/nueva" element={<PolizaCreatePage />} />
          </Routes>
        </MemoryRouter>
      </ConSesion>,
    );
    await screen.findByTestId('campo-cliente_id');
    expect(screen.queryByTestId('btn-crear-cliente-rapido')).not.toBeInTheDocument();
  });

  it('D4 · las observaciones se escriben en el paso 2, se ven en el resumen y viajan con la póliza', async () => {
    vi.mocked(emision.emitirPoliza).mockResolvedValue({ id: 9 } as polizas.PolizaDetalle);
    const usuario = userEvent.setup();
    await hastaElPasoCuatro(usuario, 'Entregar original en sede');

    expect(screen.getByTestId('resumen-observaciones')).toHaveTextContent('Entregar original en sede');
    await usuario.click(screen.getByTestId('btn-confirmar-poliza'));

    expect(await screen.findByText('listado')).toBeInTheDocument();
    const [formulario] = vi.mocked(emision.emitirPoliza).mock.calls[0];
    expect(formulario.observaciones).toBe('Entregar original en sede');
    expect(emision.cuerpoDeEmision({ ...formulario, observaciones: '  x  ' }).observaciones).toBe('x');
  });

  it('D1 · el contrato es un documento adicional opcional que viaja con la póliza', async () => {
    vi.mocked(emision.emitirPoliza).mockResolvedValue({ id: 9 } as polizas.PolizaDetalle);
    const usuario = userEvent.setup();
    await hastaElPasoCuatro(usuario);

    expect(screen.getByTestId('resumen-observaciones')).toHaveTextContent('—');
    expect(await screen.findByTestId('documentos-adicionales')).toHaveTextContent('Contrato');
    expect(screen.queryByTestId('documentos-obligatorios')).not.toBeInTheDocument();
    await usuario.upload(screen.getByTestId('documento-contrato-archivo'), pdf('contrato.pdf'));
    expect(screen.getByTestId('documento-contrato-nombre')).toHaveTextContent('contrato.pdf');
    await usuario.click(screen.getByTestId('btn-confirmar-poliza'));

    expect(await screen.findByText('listado')).toBeInTheDocument();
    const [, archivos] = vi.mocked(emision.emitirPoliza).mock.calls[0];
    expect(Object.keys(archivos ?? {})).toEqual(['contrato']);
  });

  it('D1 · si la línea exige el contrato, se pide como obligatorio y no como adicional', async () => {
    vi.mocked(documentos.documentosRequeridos).mockResolvedValue([
      { tipo: 'contrato', etiqueta: 'Contrato', origen: 'cargar' },
    ]);
    const usuario = userEvent.setup();
    await hastaElPasoCuatro(usuario);

    expect(await screen.findByTestId('documentos-obligatorios')).toHaveTextContent('Contrato');
    // HU-052: la sección de adicionales queda sólo con «Cargar otro documento».
    expect(screen.getByTestId('documentos-adicionales')).not.toHaveTextContent('Contrato');
    await usuario.click(screen.getByTestId('btn-confirmar-poliza'));
    expect(screen.getByTestId('error-documento_contrato')).toHaveTextContent('Carga contrato: es obligatorio');
    expect(emision.emitirPoliza).not.toHaveBeenCalled();
  });
});

describe('HU-052 · otros documentos con nombre en el paso 4', () => {
  const pdf = (nombre: string) => new File(['%PDF-1.4'], nombre, { type: 'application/pdf' });

  async function hastaElPasoCuatro(usuario: ReturnType<typeof userEvent.setup>) {
    montar();
    await pasoUno(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));
    await pasoDos(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await usuario.type(screen.getByTestId('campo-prima_neta'), '1000000');
    await usuario.click(screen.getByTestId('btn-siguiente'));
    expect(paso()).toHaveTextContent('Paso 4 de 4');
    expedicion();
    await screen.findByTestId('btn-cargar-otro-documento');
  }

  it('CA-1 · carga varios documentos, cada uno con su nombre, y viajan con la póliza', async () => {
    vi.mocked(emision.emitirPoliza).mockResolvedValue({ id: 9 } as polizas.PolizaDetalle);
    const usuario = userEvent.setup();
    await hastaElPasoCuatro(usuario);

    await usuario.upload(screen.getByTestId('otro-documento-archivo'), pdf('scan001.pdf'));
    await usuario.upload(screen.getByTestId('otro-documento-archivo'), pdf('scan002.pdf'));
    await usuario.upload(screen.getByTestId('otro-documento-archivo'), pdf('borrar.pdf'));
    expect(screen.getAllByTestId('otro-documento')).toHaveLength(3);
    const nombres = screen.getAllByTestId('otro-documento-nombre');
    await usuario.type(nombres[0], 'Cámara de comercio');
    await usuario.type(nombres[1], 'Pagaré');
    await usuario.click(screen.getAllByTestId('otro-documento-quitar')[2]);
    expect(screen.getAllByTestId('otro-documento')).toHaveLength(2);
    await usuario.click(screen.getByTestId('btn-confirmar-poliza'));

    expect(await screen.findByText('listado')).toBeInTheDocument();
    const [, , otros] = vi.mocked(emision.emitirPoliza).mock.calls[0];
    expect((otros ?? []).map((o) => [o.archivo.name, o.nombre])).toEqual([
      ['scan001.pdf', 'Cámara de comercio'],
      ['scan002.pdf', 'Pagaré'],
    ]);
  });

  it('CA-2 · sin nombre no se guarda y se marca la fila', async () => {
    const usuario = userEvent.setup();
    await hastaElPasoCuatro(usuario);
    await usuario.upload(screen.getByTestId('otro-documento-archivo'), pdf('scan.pdf'));
    await usuario.click(screen.getByTestId('btn-confirmar-poliza'));

    expect(screen.getByTestId('error-otro-documento-fila')).toHaveTextContent('Escribe el nombre del documento');
    expect(emision.emitirPoliza).not.toHaveBeenCalled();
    await usuario.type(screen.getByTestId('otro-documento-nombre'), 'Factura');
    expect(screen.queryByTestId('error-otro-documento-fila')).not.toBeInTheDocument();
  });

  it('CA-2 · un formato no permitido no se agrega', async () => {
    const usuario = userEvent.setup({ applyAccept: false });
    await hastaElPasoCuatro(usuario);
    await usuario.upload(screen.getByTestId('otro-documento-archivo'), new File(['MZ'], 'programa.exe'));

    expect(screen.getByTestId('error-otro-documento')).toHaveTextContent('Formato no permitido');
    expect(screen.queryByTestId('otro-documento')).not.toBeInTheDocument();
  });

  it('un 422 del API en un otro documento se muestra en su fila', async () => {
    vi.mocked(emision.emitirPoliza).mockRejectedValue(
      new ApiError(422, { mensaje: 'El archivo no es un PDF válido', campo: 'otro_documento_1' }),
    );
    const usuario = userEvent.setup();
    await hastaElPasoCuatro(usuario);
    await usuario.upload(screen.getByTestId('otro-documento-archivo'), pdf('a.pdf'));
    await usuario.upload(screen.getByTestId('otro-documento-archivo'), pdf('b.pdf'));
    const nombres = screen.getAllByTestId('otro-documento-nombre');
    await usuario.type(nombres[0], 'Pagaré');
    await usuario.type(nombres[1], 'Factura');
    await usuario.click(screen.getByTestId('btn-confirmar-poliza'));

    const filas = await screen.findAllByTestId('otro-documento');
    await waitFor(() => expect(filas[1]).toHaveTextContent('El archivo no es un PDF válido'));
    expect(filas[0]).not.toHaveTextContent('no es un PDF');
  });

  it('el multipart lleva cada archivo en otros_documentos y los nombres en JSON', async () => {
    const real = await vi.importActual<typeof import('../../api/emision')>('../../api/emision');
    const formulario = real.formularioConDocumentos(real.formularioVacio(), {}, [
      { clave: 1, archivo: pdf('a.pdf'), nombre: ' Pagaré ' },
      { clave: 2, archivo: pdf('b.pdf'), nombre: 'Factura' },
    ]);
    expect(formulario.getAll('otros_documentos').map((f) => (f as File).name)).toEqual(['a.pdf', 'b.pdf']);
    expect(JSON.parse(formulario.get('otros_nombres') as string)).toEqual(['Pagaré', 'Factura']);
    expect(real.formularioConDocumentos(real.formularioVacio(), {}).has('otros_nombres')).toBe(false);
  });
});
