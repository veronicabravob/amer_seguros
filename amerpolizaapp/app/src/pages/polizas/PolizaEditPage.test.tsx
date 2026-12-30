/** HU-056 — editar una póliza emitida: la pantalla y el cuerpo del PATCH. */

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as api from '../../api/edicion';
import { ConSesion } from '../../test/sesion';
import { usuarioDePrueba } from '../../test/usuario';
import PolizaEditPage from './PolizaEditPage';

vi.mock('../../api/edicion', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/edicion')>()),
  obtenerEdicion: vi.fn(),
  editarPoliza: vi.fn(),
}));

const SIN_BLOQUEOS: api.BloqueosEdicion = { dinero: '', vigencia: '', periodicidad: '', aseguradora: '', ramo: '', asegurados: '' };

function edicion(extra: Partial<api.EdicionPoliza> = {}, valores: Partial<api.ValoresEdicion> = {}): api.EdicionPoliza {
  return {
    poliza_id: 7,
    estado: 'Vigente',
    valores: {
      tipo: 'Individual',
      numero: 'POL-001',
      cliente_id: 1,
      asegurado_id: null,
      relacion_asegurado: 'Tomador y asegurado',
      aseguradora_id: 10,
      ramo_id: 20,
      tipo_colectivo: '',
      numero_asegurados: null,
      criterio_agrupacion: '',
      polizas_a_agrupar: null,
      riesgo: 'Placa ABC123',
      renovable: true,
      beneficiario_oneroso_nombre: '',
      beneficiario_oneroso_documento: '',
      beneficiario_en_remision: false,
      vendedor_id: 30,
      observaciones: '',
      fecha_expedicion: '2026-11-01',
      fecha_inicio: '2026-11-01',
      fecha_fin: '2027-11-01',
      periodicidad: 'Mensual',
      forma_pago: 'Financiado',
      numero_cuotas: null,
      dia_pago: null,
      prima_neta: '1000000.00',
      gastos_expedicion: '0.00',
      pct_iva: '19.00',
      pct_comision: '10.00',
      valor_asegurado: '50000000.00',
      ...valores,
    },
    cliente: { id: 1, nombre: 'Cliente Prueba Uno', documento: '1000001' },
    asegurado: null,
    vendedor: 'Vendedor Uno',
    anexos: { cantidad: 0, prima_neta: '0.00' },
    riesgos_activos: 0,
    ve_comision: true,
    opciones: {
      aseguradoras: [
        { id: 10, nombre: 'Aseguradora Prueba', activa: true },
        { id: 11, nombre: 'Otra Aseguradora', activa: true },
      ],
      ramos: [
        { id: 20, nombre: 'Autos', activo: true, aseguradoras: [10, 11], admite_beneficiario: true },
        { id: 21, nombre: 'Hogar', activo: true, aseguradoras: [10], admite_beneficiario: false },
      ],
      vendedores: [
        { id: 30, nombre: 'Vendedor Uno', sede: 'Bogotá', activo: true },
        { id: 31, nombre: 'Vendedor Dos', sede: 'Medellín', activo: true },
      ],
      relaciones: ['Tomador y asegurado', 'Cónyuge', 'Hijo(a)'],
    },
    bloqueos: SIN_BLOQUEOS,
    ...extra,
  };
}

function montar(rol = 'Administrador') {
  return render(
    <ConSesion usuario={usuarioDePrueba(rol)}>
      <MemoryRouter initialEntries={['/polizas/7/editar']}>
        <Routes>
          <Route path="/polizas/:id/editar" element={<PolizaEditPage />} />
          <Route path="/polizas/:id" element={<div data-testid="detalle">detalle</div>} />
        </Routes>
      </MemoryRouter>
    </ConSesion>,
  );
}

beforeEach(() => {
  vi.mocked(api.obtenerEdicion).mockReset().mockResolvedValue(edicion());
  vi.mocked(api.editarPoliza).mockReset();
});

describe('HU-056 · pantalla de edición', () => {
  it('carga los datos actuales de la póliza', async () => {
    montar();
    expect(await screen.findByTestId('campo-numero')).toHaveValue('POL-001');
    expect(vi.mocked(api.obtenerEdicion).mock.calls[0][0]).toBe(7);
    expect(screen.getByTestId('campo-cliente_id')).toHaveValue('Cliente Prueba Uno');
    expect(screen.getByTestId('campo-prima_neta')).toHaveValue('1.000.000');
    expect(screen.getByTestId('campo-vendedor_id')).toHaveValue('30');
    expect(screen.getByTestId('campo-pct_comision')).toHaveValue('10');
    expect(screen.queryByTestId('edicion-bloqueos')).not.toBeInTheDocument();
  });

  it('envía sólo lo que cambió y vuelve al detalle', async () => {
    vi.mocked(api.editarPoliza).mockResolvedValue({} as never);
    const usuario = userEvent.setup();
    montar();
    await screen.findByTestId('campo-numero');
    await usuario.selectOptions(screen.getByTestId('campo-vendedor_id'), '31');
    const prima = screen.getByTestId('campo-prima_neta');
    await usuario.clear(prima);
    await usuario.type(prima, '1200000');
    await usuario.click(screen.getByTestId('btn-guardar-edicion'));
    await screen.findByTestId('detalle');
    expect(api.editarPoliza).toHaveBeenCalledWith(7, { vendedor_id: 31, prima_neta: '1200000' });
  });

  it('sin cambios no llama al API', async () => {
    const usuario = userEvent.setup();
    montar();
    await screen.findByTestId('campo-numero');
    await usuario.click(screen.getByTestId('btn-guardar-edicion'));
    expect(screen.getByTestId('edicion-error')).toHaveTextContent('No cambiaste ningún dato');
    expect(api.editarPoliza).not.toHaveBeenCalled();
  });

  it('valida en la pantalla antes de enviar', async () => {
    const usuario = userEvent.setup();
    montar();
    await screen.findByTestId('campo-numero');
    await usuario.clear(screen.getByTestId('campo-numero'));
    await usuario.clear(screen.getByTestId('campo-prima_neta'));
    await usuario.type(screen.getByTestId('campo-prima_neta'), '0');
    await usuario.click(screen.getByTestId('btn-guardar-edicion'));
    expect(screen.getByTestId('error-numero')).toBeInTheDocument();
    expect(screen.getByTestId('error-prima_neta')).toBeInTheDocument();
    expect(api.editarPoliza).not.toHaveBeenCalled();
  });

  it('muestra el error del backend en su campo', async () => {
    vi.mocked(api.editarPoliza).mockRejectedValue(
      new ApiError(409, { codigo: 'numero_duplicado', mensaje: 'Ya existe una póliza con ese número', campo: 'numero' }),
    );
    const usuario = userEvent.setup();
    montar();
    const numero = await screen.findByTestId('campo-numero');
    await usuario.clear(numero);
    await usuario.type(numero, 'POL-002');
    await usuario.click(screen.getByTestId('btn-guardar-edicion'));
    expect(await screen.findByTestId('error-numero')).toHaveTextContent('Ya existe una póliza con ese número');
    expect(screen.getByTestId('edicion-error')).toHaveTextContent('Ya existe una póliza con ese número');
  });

  it('los bloqueos deshabilitan sus campos y se explican', async () => {
    vi.mocked(api.obtenerEdicion).mockResolvedValue(
      edicion({
        estado: 'Cancelada',
        bloqueos: {
          ...SIN_BLOQUEOS,
          dinero: 'La póliza está cancelada: sólo se corrigen datos',
          vigencia: 'La póliza está cancelada: sólo se corrigen datos',
          aseguradora: 'La póliza está cancelada: sólo se corrigen datos',
        },
      }),
    );
    montar();
    await screen.findByTestId('campo-numero');
    expect(screen.getByTestId('edicion-bloqueos')).toHaveTextContent('La póliza está cancelada');
    expect(screen.getByTestId('campo-prima_neta')).toBeDisabled();
    expect(screen.getByTestId('campo-fecha_inicio')).toBeDisabled();
    expect(screen.getByTestId('campo-aseguradora_id')).toBeDisabled();
    expect(screen.getByTestId('campo-numero')).toBeEnabled();
  });

  it('sin permiso de comisiones no se ve el % de comisión', async () => {
    vi.mocked(api.obtenerEdicion).mockResolvedValue(edicion({ ve_comision: false }, { pct_comision: null }));
    montar();
    await screen.findByTestId('campo-numero');
    expect(screen.queryByTestId('campo-pct_comision')).not.toBeInTheDocument();
  });

  it('con anexos aclara que la prima es la inicial', async () => {
    vi.mocked(api.obtenerEdicion).mockResolvedValue(edicion({ anexos: { cantidad: 2, prima_neta: '300000.00' } }));
    montar();
    expect(await screen.findByTestId('edicion-anexos')).toHaveTextContent('2 anexos');
  });

  it('al cambiar a una aseguradora sin el ramo, el ramo se limpia', async () => {
    vi.mocked(api.obtenerEdicion).mockResolvedValue(edicion({}, { ramo_id: 21 }));
    const usuario = userEvent.setup();
    montar();
    await screen.findByTestId('campo-numero');
    await usuario.selectOptions(screen.getByTestId('campo-aseguradora_id'), '11');
    await waitFor(() => expect(screen.getByTestId('campo-ramo_id')).toHaveValue(''));
    await usuario.click(screen.getByTestId('btn-guardar-edicion'));
    expect(screen.getByTestId('error-ramo_id')).toBeInTheDocument();
  });
});

describe('HU-059 · plan de pago en Prima y cobro', () => {
  it('cambia el número de cuotas y el día de pago', async () => {
    vi.mocked(api.editarPoliza).mockResolvedValue({} as never);
    const usuario = userEvent.setup();
    montar();
    await screen.findByTestId('campo-numero');
    expect(screen.getByTestId('campo-forma_pago')).toHaveValue('Financiado');
    await usuario.selectOptions(screen.getByTestId('campo-numero_cuotas'), '10');
    await usuario.type(screen.getByTestId('campo-dia_pago'), '16');
    await usuario.click(screen.getByTestId('btn-guardar-edicion'));
    await screen.findByTestId('detalle');
    expect(api.editarPoliza).toHaveBeenCalledWith(7, { numero_cuotas: 10, dia_pago: 16 });
  });

  it('Contado oculta cuotas y día y pasa la periodicidad a Única', async () => {
    vi.mocked(api.obtenerEdicion).mockResolvedValue(edicion({}, { numero_cuotas: 6, dia_pago: 5 }));
    vi.mocked(api.editarPoliza).mockResolvedValue({} as never);
    const usuario = userEvent.setup();
    montar();
    await screen.findByTestId('campo-numero');
    expect(screen.getByTestId('campo-dia_pago')).toHaveValue('5');
    await usuario.selectOptions(screen.getByTestId('campo-forma_pago'), 'Contado');
    expect(screen.queryByTestId('campo-dia_pago')).not.toBeInTheDocument();
    expect(screen.queryByTestId('campo-numero_cuotas')).not.toBeInTheDocument();
    expect(screen.getByTestId('campo-periodicidad')).toHaveValue('Unica');
    await usuario.click(screen.getByTestId('btn-guardar-edicion'));
    await screen.findByTestId('detalle');
    expect(api.editarPoliza).toHaveBeenCalledWith(7, {
      periodicidad: 'Unica',
      forma_pago: 'Contado',
      numero_cuotas: null,
      dia_pago: null,
    });
  });

  it('un día de pago fuera de 1 a 31 no se envía', async () => {
    const usuario = userEvent.setup();
    montar();
    await screen.findByTestId('campo-numero');
    await usuario.type(screen.getByTestId('campo-dia_pago'), '40');
    await usuario.click(screen.getByTestId('btn-guardar-edicion'));
    expect(screen.getByTestId('error-dia_pago')).toHaveTextContent('El día de pago va de 1 a 31');
    expect(api.editarPoliza).not.toHaveBeenCalled();
  });

  it('el bloqueo de la periodicidad también bloquea la forma, las cuotas y el día', async () => {
    vi.mocked(api.obtenerEdicion).mockResolvedValue(
      edicion({ bloqueos: { ...SIN_BLOQUEOS, periodicidad: 'La póliza está cancelada: sólo se corrigen datos' } }),
    );
    montar();
    await screen.findByTestId('campo-numero');
    for (const campo of ['forma_pago', 'periodicidad', 'numero_cuotas', 'dia_pago']) {
      expect(screen.getByTestId(`campo-${campo}`)).toBeDisabled();
    }
  });
});

describe('api/edicion', () => {
  it('cuerpoDeEdicion manda sólo los cambios, con el tipo del API', () => {
    const original = api.formularioDeEdicion(edicion());
    const f = { ...original, pct_iva: '0', fecha_expedicion: '2026-12-15', relacion_asegurado: 'Cónyuge', asegurado_id: 5 };
    expect(api.cuerpoDeEdicion(f, original)).toEqual({
      pct_iva: '0',
      fecha_expedicion: '2026-12-15',
      relacion_asegurado: 'Cónyuge',
      asegurado_id: 5,
    });
    expect(api.cuerpoDeEdicion(original, original)).toEqual({});
  });

  it('validarEdicion revisa la vigencia sólo si cambió', () => {
    const original = api.formularioDeEdicion(edicion());
    expect(api.validarEdicion({ ...original, fecha_fin: '2026-10-01' }, original, 'Individual')).toHaveProperty('fecha_fin');
    expect(api.validarEdicion(original, original, 'Individual')).toEqual({});
  });

  it('HU-051: la expedición es obligatoria y puede ser posterior al inicio', () => {
    const original = api.formularioDeEdicion(edicion());
    expect(api.validarEdicion({ ...original, fecha_expedicion: '' }, original, 'Individual')).toHaveProperty('fecha_expedicion');
    expect(api.validarEdicion({ ...original, fecha_expedicion: '2026-12-15' }, original, 'Individual')).toEqual({});
  });

  it('motivosDeBloqueo no repite motivos', () => {
    expect(api.motivosDeBloqueo({ ...SIN_BLOQUEOS, dinero: 'A', vigencia: 'A', ramo: 'B' })).toEqual(['A', 'B']);
  });
});
