/** HU-050 — riesgos de la colectiva en el asistente de emisión (pasos 1 a 4). */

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

vi.mock('../../api/emision', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/emision')>()),
  listarVendedoresAsignables: vi.fn(),
  obtenerBorrador: vi.fn(),
  guardarBorrador: vi.fn(),
  descartarBorrador: vi.fn(),
  emitirPoliza: vi.fn(),
  validarNumero: vi.fn(),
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
}));

const comision = (aseguradora_id: number) => ({ aseguradora_id, aseguradora_nombre: '', pct: null, gastos_defecto: null });
const RAMOS = [
  { id: 10, ramo_principal: 'Autos/Vehículos', subramo: 'Flotas', riesgos_con_placa: true, comisiones: [comision(1)] },
  { id: 11, ramo_principal: 'Vida', subramo: 'Vida Grupo', riesgos_con_placa: false, comisiones: [comision(1)] },
] as unknown as ramos.Ramo[];

const liquidacion = (prima: string) =>
  ({ prima_neta: prima, pct_iva: '19.00', valor_iva: '0', gastos_expedicion: '0', total_pagar: prima, pct_comision: '10.00', valor_comision: '0', aplica_iva: true }) as polizas.LiquidacionCalculada;

const CLIENTE = { id: 4, tipo: 'Empresa', nombre: 'Empresa Ficticia SAS', tipo_documento: 'NIT', documento: '900.000.001-0', estado: 'Cliente' };

function montar() {
  return render(
    <ConSesion usuario={usuarioDePrueba('Administrador')}>
      <MemoryRouter initialEntries={['/polizas/nueva?cliente=4']}>
        <Routes>
          <Route path="/polizas" element={<div>listado</div>} />
          <Route path="/polizas/nueva" element={<PolizaCreatePage />} />
        </Routes>
      </MemoryRouter>
    </ConSesion>,
  );
}

const paso = () => screen.getByTestId('paso-actual');

beforeEach(() => {
  vi.mocked(aseguradoras.listarAseguradoras).mockReset().mockResolvedValue([{ id: 1, nombre: 'Aseguradora Ficticia', activa: true }] as never);
  vi.mocked(ramos.listarRamos).mockReset().mockResolvedValue(RAMOS);
  vi.mocked(emision.listarVendedoresAsignables).mockReset().mockResolvedValue([{ id: 1, nombre: 'Laura Gómez', sede: 'Duitama' }]);
  vi.mocked(emision.obtenerBorrador).mockReset().mockRejectedValue(new ApiError(404, { codigo: 'no_encontrado', mensaje: 'No existe' }));
  vi.mocked(emision.guardarBorrador).mockReset().mockResolvedValue({ datos: {}, paso: 1, actualizado_en: '' });
  vi.mocked(emision.validarNumero).mockReset().mockResolvedValue({ disponible: true, mensaje: '' });
  vi.mocked(emision.emitirPoliza).mockReset().mockResolvedValue({ id: 9 } as polizas.PolizaDetalle);
  vi.mocked(polizas.liquidarPoliza).mockReset().mockImplementation(async (d) => liquidacion(String(d.prima)));
  vi.mocked(clientes.obtenerCliente).mockReset().mockResolvedValue(CLIENTE as never);
  vi.mocked(clientes.listarClientes).mockReset().mockResolvedValue({ resultados: [CLIENTE] } as never);
  vi.mocked(documentos.documentosRequeridos).mockReset().mockResolvedValue([]);
});

async function pasoUno(usuario: ReturnType<typeof userEvent.setup>, ramo = '10') {
  await waitFor(() => expect(screen.getByTestId('campo-cliente_id')).toHaveValue('Empresa Ficticia SAS'));
  await usuario.click(screen.getByTestId('poliza-tipo-Colectiva'));
  await usuario.type(screen.getByTestId('campo-numero'), 'COL-1');
  await waitFor(() => expect(screen.getAllByRole('option', { name: 'Aseguradora Ficticia' })).toHaveLength(1));
  await usuario.selectOptions(screen.getByTestId('campo-aseguradora_id'), '1');
  await usuario.selectOptions(screen.getByTestId('campo-ramo_id'), ramo);
  await usuario.selectOptions(screen.getByTestId('campo-tipo_colectivo'), 'Empresarial');
}

async function agregarRiesgo(usuario: ReturnType<typeof userEvent.setup>, i: number, placa: string, prima: string) {
  await usuario.click(screen.getByTestId('btn-agregar-riesgo'));
  const fila = screen.getAllByTestId('riesgo-fila')[i];
  const campo = (id: string) => fila.querySelector(`[data-testid="${id}"]`) as HTMLInputElement;
  if (placa) await usuario.type(campo('riesgo-placa'), placa);
  await usuario.type(campo('riesgo-nombre_asegurado'), `Empleado Ficticio ${i + 1}`);
  await usuario.type(campo('riesgo-numero_identificacion'), `100000000${i + 1}`);
  if (prima) await usuario.type(campo('riesgo-prima_neta'), prima);
}

// Cada prueba recorre el asistente escribiendo varias filas: más tiempo que el de omisión.
describe('HU-050 · riesgos en el asistente', { timeout: 30_000 }, () => {
  it('CA-1 / CA-2 / CA-4 · colectiva de autos con tres riesgos: la prima es la suma', async () => {
    const usuario = userEvent.setup();
    montar();
    await pasoUno(usuario);
    // Vehículos: el número de asegurados sale de los riesgos y la ayuda ya no habla de «Asegurados».
    expect(screen.getByTestId('campo-numero_asegurados')).toHaveAttribute('readonly');
    expect(screen.getByTestId('colectiva-ayuda')).not.toHaveTextContent('pestaña «Asegurados»');
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));

    fireEvent.change(screen.getByTestId('campo-fecha_inicio'), { target: { value: '2026-12-01' } });
    fireEvent.change(screen.getByTestId('campo-fecha_fin'), { target: { value: '2027-12-01' } });
    // Sin riesgos no avanza.
    await usuario.click(screen.getByTestId('btn-siguiente'));
    expect(screen.getByTestId('error-riesgos')).toHaveTextContent('Agrega al menos un riesgo');

    await agregarRiesgo(usuario, 0, 'tst-101', '500000');
    await agregarRiesgo(usuario, 1, 'TST102', '700000');
    await agregarRiesgo(usuario, 2, 'TST103', '300000');
    expect(screen.getAllByTestId('riesgo-fecha_ingreso')[2]).toHaveValue('2026-12-01');
    expect(screen.getByTestId('riesgos-conteo')).toHaveTextContent('3 riesgos');
    expect(screen.getByTestId('riesgos-total')).toHaveTextContent('$ 1.500.000');

    await usuario.click(screen.getByTestId('btn-siguiente'));
    expect(paso()).toHaveTextContent('Paso 3 de 4');
    expect(screen.getByTestId('campo-prima_neta')).toHaveValue('1.500.000');
    expect(screen.getByTestId('campo-prima_neta')).toHaveAttribute('readonly');
    expect(screen.getByTestId('prima-riesgos')).toHaveTextContent('Suma de 3 riesgos');
    await waitFor(() => expect(polizas.liquidarPoliza).toHaveBeenLastCalledWith(expect.objectContaining({ prima: '1500000' }), expect.anything()));

    await usuario.click(screen.getByTestId('btn-siguiente'));
    expect(screen.getByTestId('resumen-riesgos')).toHaveTextContent('3 riesgos · $ 1.500.000');
    // HU-051: la fecha de expedición es obligatoria en el paso 4.
    fireEvent.change(screen.getByTestId('campo-fecha_expedicion'), { target: { value: '2026-11-25' } });
    await usuario.click(screen.getByTestId('btn-confirmar-poliza'));
    expect(await screen.findByText('listado')).toBeInTheDocument();
    const [formulario] = vi.mocked(emision.emitirPoliza).mock.calls[0];
    expect(formulario).toMatchObject({ tipo_colectivo: 'Empresarial', numero_asegurados: '3', prima_neta: '1500000' });
    expect(formulario.riesgos.map((r) => r.placa)).toEqual(['tst-101', 'TST102', 'TST103']);
    expect(documentos.documentosRequeridos).toHaveBeenLastCalledWith(expect.objectContaining({ tipo: 'Colectiva' }), expect.anything());
  });

  it('CA-3 · una placa repetida o una prima vacía no deja avanzar y se marca en su fila', async () => {
    const usuario = userEvent.setup();
    montar();
    await pasoUno(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));
    fireEvent.change(screen.getByTestId('campo-fecha_inicio'), { target: { value: '2026-12-01' } });
    fireEvent.change(screen.getByTestId('campo-fecha_fin'), { target: { value: '2027-12-01' } });
    await agregarRiesgo(usuario, 0, 'TST101', '500000');
    await agregarRiesgo(usuario, 1, 'tst101', '');
    await usuario.click(screen.getByTestId('btn-siguiente'));

    expect(paso()).toHaveTextContent('Paso 2 de 4');
    const segunda = screen.getAllByTestId('riesgo-fila')[1];
    expect(segunda).toHaveTextContent('La placa TST101 ya está en otro riesgo de la póliza');
    expect(segunda).toHaveTextContent('Este campo es obligatorio');
    // Quitar la fila limpia los errores.
    await usuario.click(screen.getAllByTestId('btn-quitar-riesgo')[1]);
    expect(screen.queryByText(/ya está en otro riesgo/)).not.toBeInTheDocument();
  });

  it('CA-3 · un 422 del API en riesgos[i].campo lleva al paso 2 y marca la fila', async () => {
    const usuario = userEvent.setup();
    vi.mocked(emision.emitirPoliza).mockRejectedValue(
      new ApiError(422, { codigo: 'entrada_invalida', mensaje: 'La fecha de ingreso debe estar dentro de la vigencia', campo: 'riesgos[0].fecha_ingreso' }),
    );
    montar();
    await pasoUno(usuario);
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));
    fireEvent.change(screen.getByTestId('campo-fecha_inicio'), { target: { value: '2026-12-01' } });
    fireEvent.change(screen.getByTestId('campo-fecha_fin'), { target: { value: '2027-12-01' } });
    await agregarRiesgo(usuario, 0, 'TST101', '500000');
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await usuario.click(screen.getByTestId('btn-siguiente'));
    // HU-051: la fecha de expedición es obligatoria en el paso 4.
    fireEvent.change(screen.getByTestId('campo-fecha_expedicion'), { target: { value: '2026-11-25' } });
    await usuario.click(screen.getByTestId('btn-confirmar-poliza'));

    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));
    expect(screen.getByTestId('error-riesgo-fecha_ingreso')).toHaveTextContent('dentro de la vigencia');
  });

  it('vida colectiva: sin placa, riesgos opcionales y asegurados escritos a mano', async () => {
    const usuario = userEvent.setup();
    montar();
    await pasoUno(usuario, '11');
    expect(screen.getByTestId('campo-numero_asegurados')).not.toHaveAttribute('readonly');
    await usuario.type(screen.getByTestId('campo-numero_asegurados'), '40');
    await usuario.click(screen.getByTestId('btn-siguiente'));
    await waitFor(() => expect(paso()).toHaveTextContent('Paso 2 de 4'));
    expect(screen.queryByTestId('riesgos-tabla')).not.toBeInTheDocument();
    await agregarRiesgo(usuario, 0, '', '250000');
    expect(screen.queryByTestId('riesgo-placa')).not.toBeInTheDocument();
  });
});
