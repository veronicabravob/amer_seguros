/** HU-029 — pestaña "Bitácora de cobro" del detalle de la póliza. */

import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../../api/client';
import * as api from '../../../api/expediente';
import * as cobros from '../../../api/cobros';
import CobrosTab from './CobrosTab';

vi.mock('../../../api/cobros', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../../api/cobros')>()),
  cambiarReciboCuota: vi.fn(),
}));

vi.mock('../../../api/expediente', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../../api/expediente')>()),
  obtenerBitacoraCobro: vi.fn(),
  registrarGestion: vi.fn(),
  registrarPago: vi.fn(),
  vistaPreviaPlan: vi.fn(),
  guardarPlanPago: vi.fn(),
}));

const gestion = (extra: Partial<api.GestionCobro> = {}): api.GestionCobro => ({
  id: 1,
  canal: 'whatsapp',
  canal_texto: 'WhatsApp',
  resultado: 'volver_a_llamar',
  resultado_texto: 'Volver a llamar',
  observacion: 'Pide que lo llamen el lunes',
  fecha_compromiso: null,
  proximo_contacto: '2026-06-20',
  registrado_por: 'Julián Castro',
  registrado_en: '2026-06-15T10:00:00Z',
  ...extra,
});

const pago = (extra: Partial<api.PagoCobro> = {}): api.PagoCobro => ({
  id: 2,
  valor: '300000',
  fecha: '2026-06-15',
  referencia: 'TRX-1',
  recibido_por: 'amer',
  recibido_por_texto: 'AMER',
  medio: 'transferencia',
  medio_texto: 'Transferencia',
  aplicaciones: [{ cuota_id: 11, numero: 1, valor: '300000' }],
  registrado_por: 'Julián Castro',
  registrado_en: '2026-06-15T11:00:00Z',
  ...extra,
});

const bitacora = (extra: Partial<api.BitacoraCobro> = {}): api.BitacoraCobro => ({
  estado: 'Pendiente',
  total_pagar: '1190000.00',
  pagado: '0',
  saldo: '1190000.00',
  fecha_compromiso: null,
  proximo_contacto: null,
  pendiente: false,
  puede_registrar: true,
  gestiones: [],
  pagos: [],
  periodicidad: 'Mensual',
  periodicidad_valor: 'Mensual',
  puede_cambiar_periodicidad: false,
  forma_pago: 'Financiado',
  dia_pago: null,
  numero_cuotas: null,
  valores_cuotas: [],
  puede_cambiar_plan: false,
  plan_texto: 'Financiado · Mensual',
  cuotas_vencidas: 0,
  saldo_vencido: '0',
  cuotas: [],
  ...extra,
});

beforeEach(() => {
  vi.mocked(api.obtenerBitacoraCobro).mockReset().mockResolvedValue(bitacora());
  vi.mocked(api.registrarGestion).mockReset().mockResolvedValue(gestion());
  vi.mocked(api.registrarPago).mockReset();
});

describe('HU-029 · bitácora de cobro', () => {
  it('CA-1 · registra la gestión con canal, resultado, observación y próximo contacto', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.obtenerBitacoraCobro)
      .mockResolvedValueOnce(bitacora())
      .mockResolvedValueOnce(bitacora({ gestiones: [gestion()] }));
    render(<CobrosTab polizaId={7} />);
    await screen.findByTestId('cobros-vacio');

    await usuario.click(screen.getByTestId('btn-registrar-gestion'));
    await usuario.selectOptions(screen.getByTestId('gestion-canal'), 'whatsapp');
    await usuario.selectOptions(screen.getByTestId('gestion-resultado'), 'volver_a_llamar');
    await usuario.type(screen.getByTestId('gestion-observacion'), 'Pide que lo llamen el lunes');
    await usuario.type(screen.getByTestId('gestion-proximo'), '2026-06-20');
    await usuario.click(screen.getByTestId('btn-guardar-gestion'));

    await waitFor(() =>
      expect(api.registrarGestion).toHaveBeenCalledWith(7, {
        canal: 'whatsapp',
        resultado: 'volver_a_llamar',
        observacion: 'Pide que lo llamen el lunes',
        fecha_compromiso: null,
        proximo_contacto: '2026-06-20',
      }),
    );
    const entrada = await screen.findByTestId('cobro-entrada');
    expect(entrada).toHaveTextContent('WhatsApp');
    expect(within(entrada).getByTestId('cobro-resultado')).toHaveTextContent('Volver a llamar');
    expect(entrada).toHaveTextContent('Próximo contacto: 20/06/2026');
    expect(entrada).toHaveTextContent('Julián Castro');
  });

  it('CA-2 · "Pago comprometido" pide la fecha y la póliza muestra el estado', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.obtenerBitacoraCobro)
      .mockResolvedValueOnce(bitacora())
      .mockResolvedValueOnce(bitacora({ estado: 'Pago comprometido', fecha_compromiso: '2026-06-18' }));
    render(<CobrosTab polizaId={7} />);
    await usuario.click(await screen.findByTestId('btn-registrar-gestion'));
    expect(screen.queryByTestId('gestion-compromiso')).not.toBeInTheDocument();
    await usuario.selectOptions(screen.getByTestId('gestion-resultado'), 'pago_comprometido');
    await usuario.type(screen.getByTestId('gestion-compromiso'), '2026-06-18');
    await usuario.type(screen.getByTestId('gestion-observacion'), 'Paga el jueves');
    await usuario.click(screen.getByTestId('btn-guardar-gestion'));

    await waitFor(() => expect(screen.getByTestId('cobro-estado')).toHaveTextContent('Pago comprometido'));
    expect(screen.getByTestId('cobro-fecha-compromiso')).toHaveTextContent('18/06/2026');
    expect(vi.mocked(api.registrarGestion).mock.calls[0][1].fecha_compromiso).toBe('2026-06-18');
  });

  it('CA-3 · registra el pago y un exceso se muestra en el campo', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.registrarPago).mockRejectedValueOnce(
      new ApiError(422, { mensaje: 'El pago no puede exceder el saldo pendiente ($ 1.190.000)', campo: 'valor' }),
    );
    render(<CobrosTab polizaId={7} />);
    await usuario.click(await screen.findByTestId('btn-registrar-pago'));
    await usuario.type(screen.getByTestId('pago-valor'), '2.000.000');
    await usuario.click(screen.getByTestId('btn-guardar-pago'));
    expect(await screen.findByTestId('pago-valor-error')).toHaveTextContent('no puede exceder');
    expect(vi.mocked(api.registrarPago).mock.calls[0][1].valor).toBe('2000000');
    // HU-033 D6: por omisión AMER, transferencia y las cuotas más antiguas.
    expect(vi.mocked(api.registrarPago).mock.calls[0][1]).toMatchObject({
      recibido_por: 'amer',
      medio: 'transferencia',
      cuota_id: null,
    });
  });

  it('CA-3 · saldo y pagos en la línea de tiempo', async () => {
    vi.mocked(api.obtenerBitacoraCobro).mockResolvedValue(
      bitacora({
        pagado: '300000',
        saldo: '890000',
        pagos: [pago()],
        gestiones: [gestion()],
      }),
    );
    render(<CobrosTab polizaId={7} />);
    expect(await screen.findByTestId('cobro-saldo')).toHaveTextContent('$ 890.000');
    const entradas = screen.getAllByTestId('cobro-entrada');
    expect(entradas[0]).toHaveTextContent('Pago de $ 300.000');
    expect(entradas[0]).toHaveTextContent('Ref. TRX-1');
    expect(entradas[0]).toHaveTextContent('Recibió AMER · Transferencia');
    expect(entradas[0]).toHaveTextContent('Cuota 1');
  });

  it('CA-4 · sin `cobros.registrar` es de sólo lectura', async () => {
    vi.mocked(api.obtenerBitacoraCobro).mockResolvedValue(bitacora({ puede_registrar: false, gestiones: [gestion()] }));
    render(<CobrosTab polizaId={7} />);
    expect(await screen.findByTestId('cobros-solo-lectura')).toBeInTheDocument();
    expect(screen.queryByTestId('btn-registrar-gestion')).not.toBeInTheDocument();
    expect(screen.queryByTestId('btn-registrar-pago')).not.toBeInTheDocument();
  });

  it('CA-5 · marca "Pendiente hoy" cuando llega el próximo contacto', async () => {
    vi.mocked(api.obtenerBitacoraCobro).mockResolvedValue(bitacora({ pendiente: true, proximo_contacto: '2026-06-15' }));
    render(<CobrosTab polizaId={7} />);
    expect(await screen.findByTestId('cobro-pendiente')).toHaveTextContent('Pendiente hoy');
  });

  it('sin saldo no se registran pagos y un error de carga se muestra', async () => {
    vi.mocked(api.obtenerBitacoraCobro).mockResolvedValueOnce(bitacora({ saldo: '0', estado: 'Pagada' }));
    const { unmount } = render(<CobrosTab polizaId={7} />);
    expect(await screen.findByTestId('btn-registrar-pago')).toBeDisabled();
    unmount();
    vi.mocked(api.obtenerBitacoraCobro).mockRejectedValueOnce(new ApiError(403, { mensaje: 'Tu rol no tiene permiso' }));
    render(<CobrosTab polizaId={7} />);
    expect(await screen.findByText('Tu rol no tiene permiso')).toBeInTheDocument();
  });
});

const cuota = (numero: number, extra: Partial<api.CuotaCartera> = {}): api.CuotaCartera => ({
  id: 10 + numero,
  numero,
  total_cuotas: 3,
  etiqueta: `${numero}/3`,
  fecha_vencimiento: `2026-0${numero + 5}-15`,
  valor: '100000.00',
  pagado: '0',
  saldo: '100000.00',
  estado: 'Pendiente',
  dias_mora: 0,
  ...extra,
});

describe('HU-033 · cartera de la póliza', () => {
  const plan = [
    cuota(1, { pagado: '100000.00', saldo: '0', estado: 'Pagada' }),
    cuota(2, { pagado: '40000.00', saldo: '60000.00', estado: 'Vencida', dias_mora: 10 }),
    cuota(3),
  ];

  it('muestra las cuotas con su estado y los totales', async () => {
    vi.mocked(api.obtenerBitacoraCobro).mockResolvedValue(
      bitacora({ cuotas: plan, cuotas_vencidas: 1, saldo_vencido: '60000.00', estado: 'En mora' }),
    );
    render(<CobrosTab polizaId={7} />);
    const filas = await screen.findAllByTestId('cuota-fila');
    expect(filas.map((f) => within(f).getByTestId('cuota-numero').textContent)).toEqual(['1/3', '2/3', '3/3']);
    expect(within(filas[1]).getByTestId('cuota-estado')).toHaveTextContent('Vencida · 10 días');
    expect(within(filas[1]).getByTestId('cuota-saldo')).toHaveTextContent('$ 60.000');
    expect(screen.getByTestId('cartera-totales')).toHaveTextContent('$ 300.000');
    expect(screen.getByTestId('cartera-totales')).toHaveTextContent('$ 140.000');
    expect(screen.getByTestId('cartera-totales')).toHaveTextContent('$ 160.000');
    expect(screen.getByTestId('cobro-cuotas-vencidas')).toHaveTextContent('1 · $ 60.000');
    expect(screen.getByTestId('cartera-plan-texto')).toHaveTextContent('Plan de pago: Financiado · Mensual');
    expect(screen.queryByTestId('btn-cambiar-plan')).not.toBeInTheDocument();
  });

  it('HU-060 CA-4b · muestra el recibo de la aseguradora de cada cuota y cartera lo escribe', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.obtenerBitacoraCobro).mockResolvedValue(
      bitacora({ cuotas: [cuota(1, { numero_recibo_aseguradora: 'R-100' }), cuota(2)] }),
    );
    vi.mocked(cobros.cambiarReciboCuota).mockResolvedValue({ id: 2, numero_recibo_aseguradora: 'R-200' });
    render(<CobrosTab polizaId={7} />);
    const filas = await screen.findAllByTestId('cuota-fila');
    expect(within(filas[0]).getByTestId('cuota-recibo')).toHaveTextContent('R-100');
    expect(within(filas[1]).getByTestId('cuota-recibo')).toHaveTextContent('—');

    await usuario.click(within(filas[1]).getByTestId('btn-recibo'));
    await usuario.type(within(filas[1]).getByTestId('campo-recibo'), 'R-200{Enter}');
    expect(cobros.cambiarReciboCuota).toHaveBeenCalledWith(12, 'R-200');
    await waitFor(() => expect(api.obtenerBitacoraCobro).toHaveBeenCalledTimes(2));
  });

  it('HU-060 · sin cobros.registrar el recibo no se edita', async () => {
    vi.mocked(api.obtenerBitacoraCobro).mockResolvedValue(
      bitacora({ puede_registrar: false, cuotas: [cuota(1, { numero_recibo_aseguradora: 'R-100' })] }),
    );
    render(<CobrosTab polizaId={7} />);
    const [fila] = await screen.findAllByTestId('cuota-fila');
    expect(within(fila).getByTestId('cuota-recibo')).toHaveTextContent('R-100');
    expect(within(fila).queryByTestId('btn-recibo')).toBeNull();
  });

  it('sin valor por cobrar no hay tabla', async () => {
    render(<CobrosTab polizaId={7} />);
    expect(await screen.findByTestId('cartera-vacia')).toHaveTextContent('Sin valor por cobrar');
    expect(screen.getByTestId('cobro-cuotas-vencidas')).toHaveTextContent('Ninguna');
  });

  it('el pago lleva quién recibió, el medio y la cuota elegida', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.obtenerBitacoraCobro).mockResolvedValue(bitacora({ cuotas: plan }));
    vi.mocked(api.registrarPago).mockResolvedValue(pago());
    render(<CobrosTab polizaId={7} />);
    await usuario.click(await screen.findByTestId('btn-registrar-pago'));
    // Sólo se ofrecen las cuotas con saldo.
    const opciones = within(screen.getByTestId('pago-cuota')).getAllByRole('option');
    expect(opciones.map((o) => o.textContent)).toEqual([
      'Las cuotas más antiguas primero',
      'Cuota 2/3 · vence 15/07/2026 · saldo $ 60.000',
      'Cuota 3/3 · vence 15/08/2026 · saldo $ 100.000',
    ]);
    await usuario.type(screen.getByTestId('pago-valor'), '60.000');
    await usuario.selectOptions(screen.getByTestId('pago-recibido-por'), 'aseguradora');
    await usuario.selectOptions(screen.getByTestId('pago-medio'), 'link_aseguradora');
    await usuario.selectOptions(screen.getByTestId('pago-cuota'), '12');
    await usuario.click(screen.getByTestId('btn-guardar-pago'));

    await waitFor(() =>
      expect(api.registrarPago).toHaveBeenCalledWith(
        7,
        expect.objectContaining({
          valor: '60000',
          recibido_por: 'aseguradora',
          medio: 'link_aseguradora',
          cuota_id: 12,
        }),
      ),
    );
  });

  describe('HU-059 · plan de pago', () => {
    const vista = (extra: Partial<api.VistaPreviaPlan> = {}): api.VistaPreviaPlan => ({
      cuotas: [
        { numero: 1, fecha_vencimiento: '2026-06-16', valor: '100000.00', pagado: '100000.00', conservada: true },
        { numero: 2, fecha_vencimiento: '2026-07-16', valor: '545000.00', pagado: '0', conservada: false },
        { numero: 3, fecha_vencimiento: '2026-08-16', valor: '545000.00', pagado: '0', conservada: false },
      ],
      pagado: '100000.00',
      pendiente: '1090000.00',
      aviso: 'Ya hay $ 100.000 pagados; el plan nuevo reparte los $ 1.090.000 pendientes',
      advertencias: [],
      ...extra,
    });

    beforeEach(() => {
      vi.mocked(api.vistaPreviaPlan).mockReset().mockResolvedValue(vista());
      vi.mocked(api.guardarPlanPago).mockReset().mockResolvedValue(bitacora());
    });

    async function abrir(extra: Partial<api.BitacoraCobro> = {}) {
      const usuario = userEvent.setup();
      vi.mocked(api.obtenerBitacoraCobro).mockResolvedValue(bitacora({ cuotas: plan, puede_cambiar_plan: true, ...extra }));
      render(<CobrosTab polizaId={7} />);
      await usuario.click(await screen.findByTestId('btn-cambiar-plan'));
      return usuario;
    }

    it('Contado oculta el número de cuotas y el día; a plazos los muestra', async () => {
      const usuario = await abrir();
      expect(screen.getByTestId('plan-numero_cuotas')).toBeInTheDocument();
      expect(screen.getByTestId('plan-dia_pago')).toBeInTheDocument();
      await usuario.selectOptions(screen.getByTestId('plan-forma_pago'), 'Contado');
      expect(screen.getByTestId('plan-periodicidad')).toHaveValue('Unica');
      expect(screen.queryByTestId('plan-numero_cuotas')).not.toBeInTheDocument();
      expect(screen.queryByTestId('plan-dia_pago')).not.toBeInTheDocument();
      await usuario.selectOptions(screen.getByTestId('plan-forma_pago'), 'Acuerdo');
      expect(screen.getByTestId('plan-periodicidad')).toHaveValue('Mensual');
      // Fraccionado sólo se ofrece si la póliza ya lo tiene.
      const formas = within(screen.getByTestId('plan-forma_pago')).getAllByRole('option').map((o) => o.textContent);
      expect(formas).toEqual(['Contado', 'Financiado', 'Acuerdo de pago']);
    });

    it('ve las cuotas antes de guardar y guarda el plan', async () => {
      const usuario = await abrir();
      await usuario.selectOptions(screen.getByTestId('plan-numero_cuotas'), '3');
      await usuario.type(screen.getByTestId('plan-dia_pago'), '16');
      expect(screen.getByTestId('plan-dia_pago-ayuda')).toHaveTextContent('El 16 de cada mes');
      await usuario.click(screen.getByTestId('plan-ver-cuotas'));
      const esperado = { forma_pago: 'Financiado', periodicidad: 'Mensual', numero_cuotas: 3, dia_pago: 16, valores_cuotas: null };
      await waitFor(() => expect(api.vistaPreviaPlan).toHaveBeenCalledWith(7, esperado));
      expect(await screen.findAllByTestId('plan-cuota')).toHaveLength(3);
      expect(screen.getAllByTestId('plan-cuota-fecha').map((c) => c.textContent)).toEqual(['16/06/2026', '16/07/2026', '16/08/2026']);
      expect(screen.getByTestId('plan-cuota-conservada')).toHaveTextContent('Con pagos');
      expect(screen.getByTestId('plan-aviso')).toHaveTextContent('Ya hay $ 100.000 pagados');
      await usuario.click(screen.getByTestId('btn-guardar-plan'));
      await waitFor(() => expect(api.guardarPlanPago).toHaveBeenCalledWith(7, esperado));
      await waitFor(() => expect(screen.queryByTestId('plan-vista')).not.toBeInTheDocument());
    });

    it('un día fuera de 1 a 31 no se envía', async () => {
      const usuario = await abrir();
      await usuario.type(screen.getByTestId('plan-dia_pago'), '45');
      await usuario.click(screen.getByTestId('plan-ver-cuotas'));
      expect(await screen.findByTestId('plan-error-dia_pago')).toHaveTextContent('El día de pago va de 1 a 31');
      expect(api.vistaPreviaPlan).not.toHaveBeenCalled();
    });

    it('acuerdo de pago: valores propios por cuota que deben sumar el total', async () => {
      const usuario = await abrir({ forma_pago: 'Acuerdo', plan_texto: 'Acuerdo de pago · Mensual' });
      await usuario.click(screen.getByTestId('plan-ver-cuotas'));
      const campos = await screen.findAllByTestId('plan-cuota-valor');
      // La cuota con pagos no se edita.
      expect(campos).toHaveLength(2);
      expect(screen.getByTestId('plan-suma')).toHaveTextContent('Suma de las cuotas: $ 1.190.000 de $ 1.190.000');
      await usuario.clear(campos[0]);
      await usuario.type(campos[0], '445000');
      expect(screen.getByTestId('plan-suma')).toHaveTextContent('Faltan $ 100.000');
      await usuario.click(screen.getByTestId('btn-guardar-plan'));
      expect(await screen.findByTestId('plan-valores_cuotas-error')).toHaveTextContent('faltan $ 100.000');
      expect(api.guardarPlanPago).not.toHaveBeenCalled();
      await usuario.clear(campos[1]);
      await usuario.type(campos[1], '645000');
      expect(screen.getByTestId('plan-suma')).not.toHaveTextContent('Faltan');
      await usuario.click(screen.getByTestId('btn-guardar-plan'));
      await waitFor(() =>
        expect(api.guardarPlanPago).toHaveBeenCalledWith(
          7,
          expect.objectContaining({ forma_pago: 'Acuerdo', valores_cuotas: ['100000', '445000', '645000'] }),
        ),
      );
    });

    it('un rechazo al guardar se muestra junto al campo o arriba', async () => {
      vi.mocked(api.guardarPlanPago).mockRejectedValue(
        new ApiError(409, { mensaje: 'La póliza está cancelada: su plan de cuotas no cambia' }),
      );
      const usuario = await abrir();
      await usuario.click(screen.getByTestId('btn-guardar-plan'));
      expect(await screen.findByTestId('plan-error')).toHaveTextContent('cancelada');
    });

    it('la póliza que ya es Fraccionado la conserva como opción', async () => {
      await abrir({ forma_pago: 'Fraccionado' });
      const formas = within(screen.getByTestId('plan-forma_pago')).getAllByRole('option').map((o) => o.textContent);
      expect(formas).toContain('Fraccionado');
      expect(screen.getByTestId('plan-forma_pago')).toHaveValue('Fraccionado');
    });
  });
});

describe('ayudas de cobro', () => {
  it('HU-033 · estado de la cuota, quién recibió y cuotas del pago', () => {
    expect(api.claseDeEstadoCuota('Vencida')).toBe('st-vencida');
    expect(api.claseDeEstadoCuota('Parcial')).toBe('st-vencer');
    expect(api.claseDeEstadoCuota('Pagada')).toBe('st-vigente');
    expect(api.claseDeEstadoCuota('Pendiente')).toBe('st-off');
    expect(api.textoDeEstadoCuota({ estado: 'Vencida', dias_mora: 1 })).toBe('Vencida · 1 día');
    expect(api.textoDeEstadoCuota({ estado: 'Parcial', dias_mora: 0 })).toBe('Parcial');
    expect(api.recibidoDe({ recibido_por_texto: 'Sin dato', medio_texto: '' })).toBe('Recibió Sin dato');
    const aplicaciones = [3, 1, 2].map((numero) => ({ cuota_id: numero, numero, valor: '1' }));
    expect(api.cuotasDe({ aplicaciones })).toBe('Cuotas 1, 2 y 3');
    expect(api.cuotasDe({ aplicaciones: [] })).toBe('');
  });

  it('claseDeEstadoCobro', () => {
    expect(api.claseDeEstadoCobro('Pagada')).toBe('st-vigente');
    expect(api.claseDeEstadoCobro('En mora')).toBe('st-vencida');
    expect(api.claseDeEstadoCobro('Pago comprometido')).toBe('st-vencer');
    expect(api.claseDeEstadoCobro('Pendiente')).toBe('st-off');
  });
});

describe('HU-034 · recibo de caja desde la cartera', () => {
  it('CA-1 · un pago recibido por AMER ofrece su recibo y la bitácora lo enlaza', async () => {
    const usuario = userEvent.setup();
    const conRecibo = pago({ recibo_id: 9, recibo_numero: 'RC01-000009' });
    vi.mocked(api.obtenerBitacoraCobro)
      .mockResolvedValueOnce(bitacora())
      .mockResolvedValue(bitacora({ pagos: [conRecibo] }));
    vi.mocked(api.registrarPago).mockResolvedValue(conRecibo);
    render(
      <MemoryRouter>
        <CobrosTab polizaId={7} />
      </MemoryRouter>,
    );
    await usuario.click(await screen.findByTestId('btn-registrar-pago'));
    await usuario.type(screen.getByTestId('pago-valor'), '300.000');
    await usuario.click(screen.getByTestId('btn-guardar-pago'));

    expect(await screen.findByTestId('pago-recibo-numero')).toHaveTextContent('RC01-000009');
    expect(screen.getByTestId('pago-recibo-ver')).toHaveAttribute('href', '/cobros/recibos/9');
    expect(await screen.findByTestId('cobro-recibo')).toHaveTextContent('RC01-000009');
    await usuario.click(screen.getByTestId('pago-recibo-cerrar'));
    expect(screen.queryByTestId('pago-recibo')).not.toBeInTheDocument();
  });

  it('CA-2 · un pago directo a la aseguradora cierra el modal sin recibo', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.registrarPago).mockResolvedValue(pago({ recibido_por: 'aseguradora', recibo_id: null }));
    render(<CobrosTab polizaId={7} />);
    await usuario.click(await screen.findByTestId('btn-registrar-pago'));
    await usuario.type(screen.getByTestId('pago-valor'), '300.000');
    await usuario.click(screen.getByTestId('btn-guardar-pago'));
    await waitFor(() => expect(screen.queryByTestId('btn-guardar-pago')).not.toBeInTheDocument());
    expect(screen.queryByTestId('pago-recibo')).not.toBeInTheDocument();
  });

  it('CA-4 · el pago anulado y su reverso se ven en la bitácora', () => {
    const entradas = api.entradasDeBitacora({
      gestiones: [],
      pagos: [
        pago({ id: 3, valor: '-300000', reversa_de_id: 2, recibo_id: 9, recibo_numero: 'RC01-000009', referencia: '', registrado_en: '2026-06-16T10:00:00Z' }),
        pago({ anulado: true, recibo_id: 9, recibo_numero: 'RC01-000009' }),
      ],
    });
    expect(entradas[0].titulo).toBe('Anulación de pago −$ 300.000');
    expect(entradas[0].detalle).not.toContain('Recibió');
    expect(entradas[0].recibo).toEqual({ id: 9, numero: 'RC01-000009' });
    expect(entradas[1].etiqueta).toBe('Anulado');
  });
});
