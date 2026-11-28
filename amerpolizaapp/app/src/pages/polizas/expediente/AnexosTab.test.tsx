/** HU-027 — pestaña "Anexos" del detalle de la póliza. */

import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../../api/client';
import * as api from '../../../api/expediente';
import AnexosTab from './AnexosTab';

vi.mock('../../../api/expediente', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../../api/expediente')>()),
  listarAnexos: vi.fn(),
  registrarAnexo: vi.fn(),
  motivosDeAnexo: vi.fn(),
}));

const anexo = (extra: Partial<api.Anexo> = {}): api.Anexo => ({
  id: 1,
  numero: 1,
  motivo_id: 2,
  motivo: 'Cambio valor asegurado',
  fecha: '2026-06-15',
  descripcion: 'Sube el valor',
  cambia_valores: false,
  anterior: null,
  nueva: null,
  creado_por: 'Laura Gómez',
  creado_en: '2026-06-15T10:00:00Z',
  ...extra,
});

const valores = (prima_total: string, valor_asegurado: string): api.ValoresAnexo => ({
  prima_neta: '0',
  valor_iva: '0',
  prima_total,
  total_pagar: prima_total,
  valor_asegurado,
});

const DISPONIBLE = { disponible: true, motivo: '' };

function montar(props: Partial<Parameters<typeof AnexosTab>[0]> = {}) {
  const alCambiar = vi.fn();
  render(
    <AnexosTab polizaId={7} puedeEditar disponibilidad={DISPONIBLE} alCambiar={alCambiar} {...props} />,
  );
  return { alCambiar };
}

beforeEach(() => {
  vi.mocked(api.listarAnexos).mockReset().mockResolvedValue([]);
  vi.mocked(api.registrarAnexo).mockReset().mockResolvedValue(anexo());
  vi.mocked(api.motivosDeAnexo)
    .mockReset()
    .mockResolvedValue([
      { id: 2, nombre: 'Cambio valor asegurado', activo: true, creado_en: '', cancelacion: false, no_renovacion: false, anexo: true },
      { id: 4, nombre: 'Prórroga', activo: true, creado_en: '', cancelacion: false, no_renovacion: false, anexo: true },
    ]);
});

describe('HU-027 · anexos', () => {
  it('sin anexos muestra el vacío', async () => {
    montar();
    expect(await screen.findByTestId('anexos-vacio')).toHaveTextContent('Esta póliza no tiene anexos');
    expect(api.listarAnexos).toHaveBeenCalledWith(7, expect.anything());
  });

  it('CA-1 · registra el anexo, recarga la lista y avisa al detalle', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.listarAnexos).mockResolvedValueOnce([]).mockResolvedValueOnce([anexo()]);
    const { alCambiar } = montar();
    await screen.findByTestId('anexos-vacio');

    await usuario.click(screen.getByTestId('btn-crear-anexo'));
    await screen.findByRole('option', { name: 'Prórroga' });
    await usuario.selectOptions(screen.getByTestId('anexo-motivo'), '2');
    await usuario.clear(screen.getByTestId('anexo-fecha'));
    await usuario.type(screen.getByTestId('anexo-fecha'), '2026-06-15');
    await usuario.type(screen.getByTestId('anexo-descripcion'), 'Sube el valor');
    await usuario.type(screen.getByTestId('anexo-prima'), '1.200.000');
    await usuario.click(screen.getByTestId('btn-guardar-anexo'));

    await waitFor(() =>
      expect(api.registrarAnexo).toHaveBeenCalledWith(7, {
        motivo_id: 2,
        fecha: '2026-06-15',
        descripcion: 'Sube el valor',
        prima_neta: '1200000',
        valor_asegurado: null,
      }),
    );
    expect(await screen.findByTestId('anexo-fila')).toHaveTextContent('Cambio valor asegurado');
    expect(alCambiar).toHaveBeenCalledTimes(1);
    expect(screen.queryByTestId('btn-guardar-anexo')).not.toBeInTheDocument();
  });

  it('CA-2 · el selector ofrece sólo los motivos de anexo que entrega el API', async () => {
    const usuario = userEvent.setup();
    montar();
    await usuario.click(await screen.findByTestId('btn-crear-anexo'));
    await screen.findByRole('option', { name: 'Prórroga' });
    const opciones = within(screen.getByTestId('anexo-motivo')).getAllByRole('option');
    expect(opciones.map((o) => o.textContent)).toEqual(['Selecciona un motivo', 'Cambio valor asegurado', 'Prórroga']);
    expect(api.motivosDeAnexo).toHaveBeenCalled();
  });

  it('CA-3 · muestra los valores anteriores y los nuevos', async () => {
    vi.mocked(api.listarAnexos).mockResolvedValue([
      anexo({ cambia_valores: true, anterior: valores('1190000', '0'), nueva: valores('1428000', '0') }),
    ]);
    montar();
    const celda = await screen.findByTestId('anexo-valores');
    expect(celda).toHaveTextContent('Prima anual: $ 1.190.000 → $ 1.428.000');
    expect(celda).not.toHaveTextContent('Valor asegurado');
  });

  it('CA-4 · póliza no vigente: botón deshabilitado con el motivo', async () => {
    montar({ disponibilidad: { disponible: false, motivo: 'La póliza está vencida: no admite anexos' } });
    expect(await screen.findByTestId('btn-crear-anexo')).toBeDisabled();
    expect(screen.getByTestId('anexos-no-disponible')).toHaveTextContent('La póliza está vencida');
  });

  it('HU-020 · sin edición la pestaña es de sólo lectura', async () => {
    montar({ puedeEditar: false });
    await screen.findByTestId('anexos-vacio');
    expect(screen.queryByTestId('btn-crear-anexo')).not.toBeInTheDocument();
  });

  it('CA-5 · el error del campo fecha se muestra junto al campo', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.registrarAnexo).mockRejectedValue(
      new ApiError(422, { codigo: 'entrada_invalida', mensaje: 'La fecha del anexo debe estar dentro de la vigencia', campo: 'fecha' }),
    );
    montar();
    await usuario.click(await screen.findByTestId('btn-crear-anexo'));
    await usuario.click(screen.getByTestId('btn-guardar-anexo'));
    expect(await screen.findByTestId('anexo-fecha-error')).toHaveTextContent('dentro de la vigencia');
    expect(screen.getByTestId('anexo-fecha')).toHaveAttribute('aria-invalid', 'true');
  });

  it('un 409 sin campo se muestra arriba del formulario', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.registrarAnexo).mockRejectedValue(
      new ApiError(409, { codigo: 'poliza_no_vigente', mensaje: 'La póliza está cancelada: no admite anexos' }),
    );
    montar();
    await usuario.click(await screen.findByTestId('btn-crear-anexo'));
    await usuario.click(screen.getByTestId('btn-guardar-anexo'));
    expect(await screen.findByTestId('anexo-error')).toHaveTextContent('cancelada');
  });

  it('error al cargar la lista', async () => {
    vi.mocked(api.listarAnexos).mockRejectedValue(new ApiError(500, { mensaje: 'Falló el servidor' }));
    montar();
    expect(await screen.findByText('Falló el servidor')).toBeInTheDocument();
  });
});

describe('api.montoDeEntrada', () => {
  it.each([
    ['', null],
    ['  ', null],
    ['1.200.000', '1200000'],
    ['$ 1.200.000,50', '1200000.50'],
    ['800000', '800000'],
  ])('%s → %s', (texto, esperado) => {
    expect(api.montoDeEntrada(texto)).toBe(esperado);
  });
});
