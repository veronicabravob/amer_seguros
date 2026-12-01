/** HU-025 — diálogo de exportación: alcance, formato, vacío y errores. */

import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as api from '../../api/exportar';
import { CLIENTES, POLIZAS, textoAlcance } from '../../data/seleccion';
import DialogoExportar from './DialogoExportar';

vi.mock('../../api/exportar', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../api/exportar')>()),
  exportar: vi.fn(),
}));

beforeEach(() => {
  vi.mocked(api.exportar).mockReset().mockResolvedValue({ nombre: 'polizas-2026-11-27.xlsx', registros: 3 });
});

describe('textoAlcance', () => {
  it('filtro y selección, singular y plural', () => {
    expect(textoAlcance(12, POLIZAS, false)).toBe('Se exportarán 12 pólizas del filtro actual');
    expect(textoAlcance(1, CLIENTES, false)).toBe('Se exportará 1 cliente del filtro actual');
    expect(textoAlcance(2, POLIZAS, true)).toBe('Se exportarán las 2 pólizas seleccionadas');
    expect(textoAlcance(1, POLIZAS, true)).toBe('Se exportará la póliza seleccionada');
    expect(textoAlcance(3, CLIENTES, true)).toBe('Se exportarán los 3 clientes seleccionados');
    expect(textoAlcance(1, CLIENTES, true)).toBe('Se exportará el cliente seleccionado');
  });
});

describe('DialogoExportar', () => {
  it('CA-1 · exporta lo filtrado en XLSX por defecto y se cierra', async () => {
    const u = userEvent.setup();
    const onCerrar = vi.fn();
    render(
      <DialogoExportar modulo="polizas" sustantivo={POLIZAS} cantidad={12} filtros={{ estado: 'por_vencer' }} onCerrar={onCerrar} />,
    );
    expect(screen.getByTestId('exportar-alcance')).toHaveTextContent('Se exportarán 12 pólizas del filtro actual.');
    expect(screen.getByTestId('exportar-formato-xlsx')).toHaveAttribute('aria-checked', 'true');
    await u.click(screen.getByTestId('btn-descargar'));
    expect(api.exportar).toHaveBeenCalledWith('polizas', { formato: 'xlsx', ids: undefined, filtros: { estado: 'por_vencer' } });
    expect(onCerrar).toHaveBeenCalled();
  });

  it('CA-2 · con selección envía los ids, no los filtros, y respeta el formato', async () => {
    const u = userEvent.setup();
    render(
      <DialogoExportar modulo="clientes" sustantivo={CLIENTES} cantidad={2} ids={[4, 9]} filtros={{ q: 'x' }} onCerrar={() => {}} />,
    );
    expect(screen.getByTestId('exportar-alcance')).toHaveTextContent('los 2 clientes seleccionados');
    await u.click(screen.getByTestId('exportar-formato-csv'));
    expect(screen.getByTestId('exportar-formato-csv')).toHaveAttribute('aria-checked', 'true');
    await u.click(screen.getByTestId('btn-descargar'));
    expect(api.exportar).toHaveBeenCalledWith('clientes', { formato: 'csv', ids: [4, 9], filtros: {} });
  });

  it('CA-5 · con cero registros avisa y no ofrece descargar', () => {
    render(<DialogoExportar modulo="polizas" sustantivo={POLIZAS} cantidad={0} filtros={{}} onCerrar={() => {}} />);
    expect(screen.getByTestId('exportar-aviso')).toHaveTextContent('No hay registros para exportar');
    expect(screen.queryByTestId('btn-descargar')).toBeNull();
    expect(screen.getByTestId('btn-cancelar-exportar')).toHaveTextContent('Cerrar');
  });

  it('un 409 del API se muestra en el aviso y el diálogo sigue abierto', async () => {
    const u = userEvent.setup();
    const onCerrar = vi.fn();
    vi.mocked(api.exportar).mockRejectedValue(
      new ApiError(409, { codigo: 'exportacion_grande', mensaje: 'La exportación tiene 6000 registros y el máximo es 5000' }),
    );
    render(<DialogoExportar modulo="polizas" sustantivo={POLIZAS} cantidad={6000} filtros={{}} onCerrar={onCerrar} />);
    await u.click(screen.getByTestId('btn-descargar'));
    expect(await screen.findByTestId('exportar-aviso')).toHaveTextContent('el máximo es 5000');
    expect(onCerrar).not.toHaveBeenCalled();
    expect(screen.getByTestId('btn-descargar')).toBeEnabled();
  });

  it('un fallo que no es del API da un mensaje genérico; cancelar cierra', async () => {
    const u = userEvent.setup();
    const onCerrar = vi.fn();
    vi.mocked(api.exportar).mockRejectedValue(new Error('x'));
    render(<DialogoExportar modulo="polizas" sustantivo={POLIZAS} cantidad={1} filtros={{}} onCerrar={onCerrar} />);
    await u.click(screen.getByTestId('btn-descargar'));
    expect(await screen.findByTestId('exportar-aviso')).toHaveTextContent('No se pudo generar el archivo');
    await u.click(screen.getByTestId('btn-cancelar-exportar'));
    expect(onCerrar).toHaveBeenCalled();
  });
});

describe('DialogoExportar · HU-042 rango de fechas', () => {
  it('CA-1 · con rango envía desde, hasta y la fecha de expedición por omisión; el alcance no da número', async () => {
    const u = userEvent.setup();
    render(
      <DialogoExportar modulo="polizas" sustantivo={POLIZAS} cantidad={40} filtros={{ aseguradora: 3 }} conRango onCerrar={() => {}} />,
    );
    expect(screen.getByTestId('exportar-fecha')).toHaveValue('expedicion');
    await u.type(screen.getByTestId('exportar-desde'), '2026-11-01');
    await u.type(screen.getByTestId('exportar-hasta'), '2026-11-30');
    expect(screen.getByTestId('exportar-alcance')).toHaveTextContent(
      'Se exportarán las pólizas del filtro actual expedidas entre el 01/11/2026 y el 30/11/2026.',
    );
    await u.click(screen.getByTestId('btn-descargar'));
    expect(api.exportar).toHaveBeenCalledWith('polizas', {
      formato: 'xlsx',
      ids: undefined,
      filtros: { aseguradora: 3, desde: '2026-11-01', hasta: '2026-11-30', fecha: 'expedicion' },
    });
  });

  it('CA-2 · por inicio de vigencia', async () => {
    const u = userEvent.setup();
    render(<DialogoExportar modulo="polizas" sustantivo={POLIZAS} cantidad={5} filtros={{}} conRango onCerrar={() => {}} />);
    await u.selectOptions(screen.getByTestId('exportar-fecha'), 'inicio');
    await u.type(screen.getByTestId('exportar-desde'), '2026-11-01');
    expect(screen.getByTestId('exportar-alcance')).toHaveTextContent('con inicio de vigencia desde el 01/11/2026');
    await u.click(screen.getByTestId('btn-descargar'));
    expect(api.exportar).toHaveBeenCalledWith('polizas', {
      formato: 'xlsx',
      ids: undefined,
      filtros: { desde: '2026-11-01', hasta: '', fecha: 'inicio' },
    });
  });

  it('CA-3 · desde posterior al hasta muestra el error y no deja descargar', async () => {
    const u = userEvent.setup();
    render(<DialogoExportar modulo="polizas" sustantivo={POLIZAS} cantidad={5} filtros={{}} conRango onCerrar={() => {}} />);
    await u.type(screen.getByTestId('exportar-desde'), '2026-11-30');
    await u.type(screen.getByTestId('exportar-hasta'), '2026-11-01');
    expect(screen.getByTestId('exportar-desde-error')).toHaveTextContent('La fecha inicial no puede ser posterior a la final');
    expect(screen.getByTestId('exportar-desde')).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByTestId('btn-descargar')).toBeDisabled();
  });

  it('sin fechas el alcance sigue con el número y no se envía rango', async () => {
    const u = userEvent.setup();
    render(<DialogoExportar modulo="polizas" sustantivo={POLIZAS} cantidad={12} filtros={{}} conRango onCerrar={() => {}} />);
    expect(screen.getByTestId('exportar-alcance')).toHaveTextContent('Se exportarán 12 pólizas del filtro actual.');
    await u.click(screen.getByTestId('btn-descargar'));
    expect(api.exportar).toHaveBeenCalledWith('polizas', { formato: 'xlsx', ids: undefined, filtros: {} });
  });

  it('con selección o sin conRango no ofrece el rango', () => {
    const { unmount } = render(
      <DialogoExportar modulo="polizas" sustantivo={POLIZAS} cantidad={2} ids={[1, 2]} filtros={{}} conRango onCerrar={() => {}} />,
    );
    expect(screen.queryByTestId('exportar-rango')).toBeNull();
    unmount();
    render(<DialogoExportar modulo="clientes" sustantivo={CLIENTES} cantidad={2} filtros={{}} onCerrar={() => {}} />);
    expect(screen.queryByTestId('exportar-rango')).toBeNull();
  });
});

describe('DialogoExportar · HU-042 rango de clientes por fecha de alta', () => {
  it('CA-8 · ofrece sólo la fecha de alta y la envía con el rango', async () => {
    const u = userEvent.setup();
    render(<DialogoExportar modulo="clientes" sustantivo={CLIENTES} cantidad={9} filtros={{ estado: 'Cliente' }} conRango onCerrar={() => {}} />);
    expect(screen.getByTestId('exportar-fecha')).toHaveValue('alta');
    expect(screen.getByTestId('exportar-fecha')).toBeDisabled();
    await u.type(screen.getByTestId('exportar-desde'), '2026-11-01');
    await u.type(screen.getByTestId('exportar-hasta'), '2026-11-30');
    expect(screen.getByTestId('exportar-alcance')).toHaveTextContent(
      'Se exportarán los clientes del filtro actual dados de alta entre el 01/11/2026 y el 30/11/2026.',
    );
    await u.click(screen.getByTestId('btn-descargar'));
    expect(api.exportar).toHaveBeenCalledWith('clientes', {
      formato: 'xlsx',
      ids: undefined,
      filtros: { estado: 'Cliente', desde: '2026-11-01', hasta: '2026-11-30', fecha: 'alta' },
    });
  });

  it('CA-8 · desde posterior al hasta no deja descargar', async () => {
    const u = userEvent.setup();
    render(<DialogoExportar modulo="clientes" sustantivo={CLIENTES} cantidad={9} filtros={{}} conRango onCerrar={() => {}} />);
    await u.type(screen.getByTestId('exportar-desde'), '2026-12-01');
    await u.type(screen.getByTestId('exportar-hasta'), '2026-11-01');
    expect(screen.getByTestId('exportar-desde-error')).toHaveTextContent('La fecha inicial no puede ser posterior a la final');
    expect(screen.getByTestId('btn-descargar')).toBeDisabled();
  });
});
