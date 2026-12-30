/** HU-060 CA-4 a CA-9 — modal del recordatorio de pago por WhatsApp. */

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as api from '../../api/cobros';
import RecordatorioModal from './RecordatorioModal';

vi.mock('../../api/cobros', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/cobros')>()),
  recordatorioDeCuota: vi.fn(),
  recordatorioDeCliente: vi.fn(),
  registrarRecordatorio: vi.fn(),
}));

const BASE: api.Recordatorio = {
  plantilla: 'recordatorio',
  texto: 'Hola, Cliente Uno.\nValor a pagar: $ 120.000\nPuedes pagar en este link: https://pagos.example/uno',
  telefono: '573001112233',
  enlace_whatsapp: 'https://wa.me/573001112233?text=Hola',
  avisos: [],
  bloqueo: null,
  enviado_en: null,
  cuotas: [7],
};

const onCerrar = vi.fn();
const onEnviado = vi.fn();
let abrir: { mock: { calls: unknown[][] }; mockRestore: () => void };

function montar() {
  return render(
    <RecordatorioModal
      destino={{ tipo: 'cuota', cuotaId: 7, titulo: 'Recordatorio · póliza P-1 · cuota 2/12' }}
      onCerrar={onCerrar}
      onEnviado={onEnviado}
    />,
  );
}

beforeEach(() => {
  onCerrar.mockReset();
  onEnviado.mockReset();
  vi.mocked(api.recordatorioDeCuota).mockReset().mockResolvedValue(BASE);
  vi.mocked(api.registrarRecordatorio).mockReset().mockResolvedValue({ registrados: 1, plantilla: 'recordatorio' });
  abrir = vi.spyOn(window, 'open').mockReturnValue(null);
});

afterEach(() => abrir.mockRestore());

describe('HU-060 · recordatorio de pago', () => {
  it('CA-4 · muestra el mensaje armado y el teléfono del cliente', async () => {
    montar();
    const texto = await screen.findByTestId('recordatorio-texto');
    expect(texto).toHaveTextContent('Valor a pagar: $ 120.000');
    expect(texto).toHaveTextContent('https://pagos.example/uno');
    expect(screen.getByTestId('recordatorio-telefono')).toHaveTextContent('+573001112233');
    expect(screen.getByTestId('recordatorio-plantilla')).toHaveValue('recordatorio');
    expect(screen.queryByTestId('recordatorio-aviso')).toBeNull();
  });

  it('CA-5 · cambiar a «Riesgo de cancelación» pide ese mensaje', async () => {
    vi.mocked(api.recordatorioDeCuota).mockImplementation(async (_id, plantilla) =>
      plantilla === 'riesgo_cancelacion'
        ? { ...BASE, plantilla: 'riesgo_cancelacion', texto: 'Si no se paga antes del 14 de julio de 2026…' }
        : BASE,
    );
    const usuario = userEvent.setup();
    montar();
    await screen.findByTestId('recordatorio-texto');
    await usuario.selectOptions(screen.getByTestId('recordatorio-plantilla'), 'riesgo_cancelacion');

    await waitFor(() => expect(screen.getByTestId('recordatorio-texto')).toHaveTextContent('14 de julio de 2026'));
    expect(api.recordatorioDeCuota).toHaveBeenLastCalledWith(7, 'riesgo_cancelacion', expect.anything());
  });

  it('CA-9 · avisa cuando la aseguradora no tiene link de pago', async () => {
    vi.mocked(api.recordatorioDeCuota).mockResolvedValue({
      ...BASE,
      avisos: ['La aseguradora no tiene link de pago configurado'],
    });
    montar();
    expect(await screen.findByTestId('recordatorio-aviso')).toHaveTextContent(
      'La aseguradora no tiene link de pago configurado',
    );
  });

  it('RN-1 · sin autorización de avisos de cobro no deja enviar', async () => {
    vi.mocked(api.recordatorioDeCuota).mockResolvedValue({
      ...BASE,
      bloqueo: 'El cliente no autorizó los avisos de cobro',
    });
    montar();
    expect(await screen.findByTestId('recordatorio-bloqueo')).toHaveTextContent('no autorizó');
    expect(screen.getByTestId('btn-enviar-whatsapp')).toBeDisabled();
  });

  it('RN-2 · si ya se envió, lo dice y pide confirmación antes de repetir', async () => {
    vi.mocked(api.recordatorioDeCuota).mockResolvedValue({ ...BASE, enviado_en: '2026-12-28T15:00:00-05:00' });
    vi.mocked(api.registrarRecordatorio)
      .mockRejectedValueOnce(
        new ApiError(409, { codigo: 'ya_enviado', mensaje: 'Ya se envió este recordatorio el 28/12/2026. ¿Enviarlo otra vez?' }),
      )
      .mockResolvedValueOnce({ registrados: 1, plantilla: 'recordatorio' });
    const usuario = userEvent.setup();
    montar();
    expect(await screen.findByTestId('recordatorio-enviado')).toHaveTextContent('Ya enviado el 28/12/2026');

    await usuario.click(screen.getByTestId('btn-enviar-whatsapp'));
    expect(await screen.findByTestId('recordatorio-confirmar')).toHaveTextContent('¿Enviarlo otra vez?');
    expect(abrir).not.toHaveBeenCalled();

    await usuario.click(screen.getByTestId('btn-confirmar-reenvio'));
    await waitFor(() => expect(api.registrarRecordatorio).toHaveBeenLastCalledWith([7], 'recordatorio', true));
    expect(abrir).toHaveBeenCalledWith(BASE.enlace_whatsapp, '_blank', 'noopener');
    expect(onEnviado).toHaveBeenCalledOnce();
  });

  it('otro error al registrar se muestra y no abre WhatsApp', async () => {
    vi.mocked(api.registrarRecordatorio).mockRejectedValueOnce(
      new ApiError(409, { codigo: 'sin_autorizacion', mensaje: 'El cliente no autorizó los avisos de cobro' }),
    );
    const usuario = userEvent.setup();
    montar();
    await screen.findByTestId('recordatorio-texto');
    await usuario.click(screen.getByTestId('btn-enviar-whatsapp'));
    expect(await screen.findByTestId('recordatorio-error')).toHaveTextContent('no autorizó');
    expect(abrir).not.toHaveBeenCalled();
    expect(onEnviado).not.toHaveBeenCalled();
  });

  it('«Copiar texto» copia el mensaje', async () => {
    const usuario = userEvent.setup();
    const escribir = vi.spyOn(navigator.clipboard, 'writeText').mockResolvedValue();
    montar();
    await screen.findByTestId('recordatorio-texto');
    await usuario.click(screen.getByTestId('btn-copiar-recordatorio'));
    expect(escribir).toHaveBeenCalledWith(BASE.texto);
    expect(screen.getByTestId('btn-copiar-recordatorio')).toHaveTextContent('Copiado');
  });

  it('un error al armar el mensaje se muestra', async () => {
    vi.mocked(api.recordatorioDeCuota).mockRejectedValue(new ApiError(404, { mensaje: 'No encontrado' }));
    montar();
    expect(await screen.findByTestId('recordatorio-error')).toHaveTextContent('No encontrado');
  });

  it('diaLocal da dd/mm/aaaa y vacío con una fecha inválida', () => {
    expect(api.diaLocal('2026-12-28T12:00:00')).toBe('28/12/2026');
    expect(api.diaLocal('ayer')).toBe('');
  });
});
