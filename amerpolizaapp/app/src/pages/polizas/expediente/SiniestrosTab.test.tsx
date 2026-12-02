/** HU-030 — pestañas "Siniestros" e "Historial" del detalle de la póliza. */

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../../api/client';
import * as api from '../../../api/expediente';
import HistorialTab from './HistorialTab';
import SiniestrosTab from './SiniestrosTab';

vi.mock('../../../api/expediente', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../../api/expediente')>()),
  listarSiniestros: vi.fn(),
  registrarSiniestro: vi.fn(),
  cambiarEstadoSiniestro: vi.fn(),
  actualizarGestionSiniestro: vi.fn(),
  estadosDeSiniestro: vi.fn(),
  historialDePoliza: vi.fn(),
}));

const SOLICITADO = { id: 1, nombre: 'Solicitado', color: '#1466D6' };
const EN_PROCESO = { id: 2, nombre: 'En proceso', color: '#C77A05' };

const siniestro = (extra: Partial<api.Siniestro> = {}): api.Siniestro => ({
  id: 9,
  numero: 1,
  fecha_ocurrencia: '2026-06-13',
  descripcion: 'Choque en la vía',
  valor_reclamado: '3500000.00',
  estado: SOLICITADO,
  fuera_de_vigencia: false,
  numero_radicado: '',
  observacion: '',
  ediciones: [],
  cambios: [{ id: 1, estado_anterior: null, estado_nuevo: 'Solicitado', usuario: 'Carlos Rincón', fecha: new Date().toISOString() }],
  ...extra,
});

function montar(puedeEditar = true) {
  const alCambiar = vi.fn();
  render(<SiniestrosTab polizaId={7} puedeEditar={puedeEditar} alCambiar={alCambiar} />);
  return { alCambiar };
}

beforeEach(() => {
  vi.mocked(api.listarSiniestros).mockReset().mockResolvedValue([]);
  vi.mocked(api.registrarSiniestro).mockReset().mockResolvedValue(siniestro());
  vi.mocked(api.cambiarEstadoSiniestro).mockReset().mockResolvedValue(siniestro({ estado: EN_PROCESO }));
  vi.mocked(api.actualizarGestionSiniestro).mockReset().mockResolvedValue(siniestro());
  vi.mocked(api.estadosDeSiniestro)
    .mockReset()
    .mockResolvedValue([SOLICITADO, EN_PROCESO].map((e) => ({ ...e, activo: true, creado_en: '' })));
  vi.mocked(api.historialDePoliza).mockReset().mockResolvedValue([]);
});

describe('HU-030 · siniestros', () => {
  it('CA-1 · registra el siniestro y queda Solicitado', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.listarSiniestros).mockResolvedValueOnce([]).mockResolvedValueOnce([siniestro()]);
    const { alCambiar } = montar();
    await screen.findByTestId('siniestros-vacio');

    await usuario.click(screen.getByTestId('btn-registrar-siniestro'));
    await usuario.clear(screen.getByTestId('siniestro-fecha'));
    await usuario.type(screen.getByTestId('siniestro-fecha'), '2026-06-13');
    await usuario.type(screen.getByTestId('siniestro-descripcion'), 'Choque en la vía');
    await usuario.type(screen.getByTestId('siniestro-valor'), '3.500.000');
    await usuario.click(screen.getByTestId('btn-guardar-siniestro'));

    await waitFor(() =>
      expect(api.registrarSiniestro).toHaveBeenCalledWith(7, {
        fecha_ocurrencia: '2026-06-13',
        descripcion: 'Choque en la vía',
        valor_reclamado: '3500000',
        confirmar_fuera_de_vigencia: false,
        numero_radicado: '',
      }),
    );
    expect(await screen.findByTestId('siniestro-estado')).toHaveTextContent('Solicitado');
    expect(screen.getByTestId('siniestro-fila')).toHaveTextContent('$ 3.500.000');
    expect(alCambiar).toHaveBeenCalled();
  });

  it('CA-2 · cambia el estado, muestra el color del catálogo y quién lo cambió', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.listarSiniestros)
      .mockResolvedValueOnce([siniestro()])
      .mockResolvedValueOnce([siniestro({ estado: EN_PROCESO })]);
    montar();
    await screen.findByRole('option', { name: 'En proceso' });
    expect(screen.queryByRole('option', { name: 'Solicitado' })).not.toBeInTheDocument();

    await usuario.selectOptions(screen.getByTestId('siniestro-cambiar-estado'), '2');

    await waitFor(() => expect(api.cambiarEstadoSiniestro).toHaveBeenCalledWith(9, 2));
    await waitFor(() => expect(screen.getByTestId('siniestro-estado')).toHaveTextContent('En proceso'));
    expect(screen.getByTestId('siniestro-estado')).toHaveAttribute('data-color', '#C77A05');
    expect(screen.getByTestId('siniestro-ultimo-cambio')).toHaveTextContent('Carlos Rincón');
  });

  it('CA-2 · un error al cambiar el estado se muestra', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.listarSiniestros).mockResolvedValue([siniestro()]);
    vi.mocked(api.cambiarEstadoSiniestro).mockRejectedValue(new ApiError(409, { mensaje: 'El siniestro ya está en ese estado' }));
    montar();
    await screen.findByRole('option', { name: 'En proceso' });
    await usuario.selectOptions(screen.getByTestId('siniestro-cambiar-estado'), '2');
    expect(await screen.findByTestId('siniestro-estado-error')).toHaveTextContent('ya está en ese estado');
  });

  it('CA-3 · fuera de la vigencia advierte y registra sólo al confirmar', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.registrarSiniestro)
      .mockRejectedValueOnce(
        new ApiError(409, { codigo: 'fuera_de_vigencia', mensaje: 'La fecha de ocurrencia está fuera de la vigencia', campo: 'fecha_ocurrencia' }),
      )
      .mockResolvedValueOnce(siniestro({ fuera_de_vigencia: true }));
    montar();
    await usuario.click(await screen.findByTestId('btn-registrar-siniestro'));
    await usuario.type(screen.getByTestId('siniestro-descripcion'), 'Daño');
    await usuario.type(screen.getByTestId('siniestro-valor'), '100');
    await usuario.click(screen.getByTestId('btn-guardar-siniestro'));

    expect(await screen.findByTestId('siniestro-advertencia')).toHaveTextContent('fuera de la vigencia');
    await usuario.click(screen.getByTestId('btn-confirmar-siniestro'));
    await waitFor(() => expect(api.registrarSiniestro).toHaveBeenCalledTimes(2));
    expect(vi.mocked(api.registrarSiniestro).mock.calls[1][1].confirmar_fuera_de_vigencia).toBe(true);
  });

  it('CA-3 · "Revisar la fecha" vuelve al formulario sin registrar', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.registrarSiniestro).mockRejectedValueOnce(
      new ApiError(409, { codigo: 'fuera_de_vigencia', mensaje: 'Fuera de la vigencia' }),
    );
    montar();
    await usuario.click(await screen.findByTestId('btn-registrar-siniestro'));
    await usuario.click(screen.getByTestId('btn-guardar-siniestro'));
    await usuario.click(await screen.findByTestId('btn-revisar-siniestro'));
    expect(screen.getByTestId('siniestro-fecha')).toBeInTheDocument();
    expect(api.registrarSiniestro).toHaveBeenCalledTimes(1);
  });

  it('un 422 con campo se muestra junto al campo', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.registrarSiniestro).mockRejectedValue(
      new ApiError(422, { mensaje: 'El valor reclamado debe ser mayor que cero', campo: 'valor_reclamado' }),
    );
    montar();
    await usuario.click(await screen.findByTestId('btn-registrar-siniestro'));
    await usuario.click(screen.getByTestId('btn-guardar-siniestro'));
    expect(await screen.findByTestId('siniestro-valor-error')).toHaveTextContent('mayor que cero');
  });

  it('sin edición no hay registrar ni cambiar estado', async () => {
    vi.mocked(api.listarSiniestros).mockResolvedValue([siniestro({ fuera_de_vigencia: true })]);
    montar(false);
    await screen.findByTestId('siniestro-fila');
    expect(screen.getByTestId('siniestro-fuera-vigencia')).toBeInTheDocument();
    expect(screen.queryByTestId('btn-registrar-siniestro')).not.toBeInTheDocument();
    expect(screen.queryByTestId('siniestro-cambiar-estado')).not.toBeInTheDocument();
  });
});

describe('HU-053 · número de radicado y observación', () => {
  const nota = 'La aseguradora pidió fotos del vehículo y el informe del tránsito; se enviaron por correo el lunes.';

  it('CA-1 · registra con el número de radicado (opcional)', async () => {
    const usuario = userEvent.setup();
    montar();
    await usuario.click(await screen.findByTestId('btn-registrar-siniestro'));
    await usuario.type(screen.getByTestId('siniestro-descripcion'), 'Daño');
    await usuario.type(screen.getByTestId('siniestro-valor'), '100');
    await usuario.type(screen.getByTestId('siniestro-radicado-nuevo'), ' RAD-2026-01 ');
    await usuario.click(screen.getByTestId('btn-guardar-siniestro'));

    await waitFor(() => expect(vi.mocked(api.registrarSiniestro).mock.calls[0][1].numero_radicado).toBe('RAD-2026-01'));
  });

  it('CA-2 · muestra las columnas y la observación larga recortada con «Ver más»', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.listarSiniestros).mockResolvedValue([siniestro({ numero_radicado: 'RAD-77', observacion: nota })]);
    montar(false);

    expect(await screen.findByTestId('siniestro-radicado')).toHaveTextContent('RAD-77');
    expect(screen.getByRole('columnheader', { name: 'N.º radicado' })).toBeInTheDocument();
    expect(screen.getByRole('columnheader', { name: 'Observación' })).toBeInTheDocument();
    const observacion = screen.getByTestId('siniestro-observacion');
    expect(observacion).toHaveAttribute('title', nota);
    expect(observacion).toHaveStyle({ whiteSpace: 'nowrap' });
    await usuario.click(screen.getByTestId('siniestro-observacion-ver'));
    expect(screen.getByTestId('siniestro-observacion')).toHaveStyle({ whiteSpace: 'pre-wrap' });
    expect(screen.getByTestId('siniestro-observacion-ver')).toHaveTextContent('Ver menos');
  });

  it('CA-2 · sin radicado ni observación muestra guiones', async () => {
    vi.mocked(api.listarSiniestros).mockResolvedValue([siniestro()]);
    montar();
    expect(await screen.findByTestId('siniestro-radicado')).toHaveTextContent('—');
    expect(screen.getByTestId('siniestro-observacion')).toHaveTextContent('—');
    expect(screen.queryByTestId('siniestro-observacion-ver')).not.toBeInTheDocument();
  });

  it('CA-3 · edita radicado y observación desde la fila y envía sólo lo que cambió', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.listarSiniestros)
      .mockResolvedValueOnce([siniestro({ numero_radicado: 'RAD-1' })])
      .mockResolvedValueOnce([siniestro({ numero_radicado: 'RAD-1', observacion: 'Perito asignado' })]);
    const { alCambiar } = montar();
    await usuario.click(await screen.findByTestId('siniestro-gestion'));
    expect(screen.getByTestId('gestion-radicado')).toHaveValue('RAD-1');
    await usuario.type(screen.getByTestId('gestion-observacion'), 'Perito asignado');
    await usuario.click(screen.getByTestId('btn-guardar-gestion'));

    await waitFor(() => expect(api.actualizarGestionSiniestro).toHaveBeenCalledWith(9, { observacion: 'Perito asignado' }));
    expect(await screen.findByTestId('siniestro-observacion')).toHaveTextContent('Perito asignado');
    expect(alCambiar).toHaveBeenCalled();
  });

  it('CA-3 · sin cambios cierra sin llamar al API; un 422 se muestra en su campo', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.listarSiniestros).mockResolvedValue([siniestro()]);
    vi.mocked(api.actualizarGestionSiniestro).mockRejectedValue(
      new ApiError(422, { mensaje: 'El número de radicado admite hasta 40 caracteres', campo: 'numero_radicado' }),
    );
    montar();
    await usuario.click(await screen.findByTestId('siniestro-gestion'));
    await usuario.click(screen.getByTestId('btn-guardar-gestion'));
    expect(api.actualizarGestionSiniestro).not.toHaveBeenCalled();
    expect(screen.queryByTestId('gestion-radicado')).not.toBeInTheDocument();

    await usuario.click(screen.getByTestId('siniestro-gestion'));
    await usuario.type(screen.getByTestId('gestion-radicado'), 'RAD');
    await usuario.click(screen.getByTestId('btn-guardar-gestion'));
    expect(await screen.findByTestId('gestion-radicado-error')).toHaveTextContent('hasta 40');
  });

  it('CA-4 · el historial de la gestión muestra quién y cuándo; sin edición sólo se consulta', async () => {
    const usuario = userEvent.setup();
    vi.mocked(api.listarSiniestros).mockResolvedValue([
      siniestro({
        observacion: 'Segunda nota',
        ediciones: [
          { id: 2, campo: 'observacion', campo_texto: 'Observación', antes: 'Primera nota', despues: 'Segunda nota', usuario: 'Laura Gómez', fecha: new Date().toISOString() },
          { id: 1, campo: 'observacion', campo_texto: 'Observación', antes: '', despues: 'Primera nota', usuario: 'Carlos Rincón', fecha: new Date().toISOString() },
        ],
      }),
    ]);
    montar(false);
    await usuario.click(await screen.findByTestId('siniestro-gestion'));

    const ediciones = screen.getAllByTestId('gestion-edicion');
    expect(ediciones).toHaveLength(2);
    expect(ediciones[0]).toHaveTextContent('Segunda nota');
    expect(ediciones[0]).toHaveTextContent('Antes: Primera nota');
    expect(ediciones[0]).toHaveTextContent('Laura Gómez');
    expect(screen.getByTestId('gestion-observacion')).toBeDisabled();
    expect(screen.queryByTestId('btn-guardar-gestion')).not.toBeInTheDocument();
  });
});

describe('HU-030 · historial', () => {
  const entrada = (extra: Partial<api.EntradaHistorial> = {}): api.EntradaHistorial => ({
    id: 1,
    tipo: 'anexo',
    etiqueta: 'Anexo',
    resumen: 'Registró el anexo N.º 1 (Cambio valor asegurado)',
    usuario: 'Laura Gómez',
    fecha: '2026-06-15T15:30:00Z',
    poliza_id: 7,
    poliza_numero: 'POL-1',
    cambios: [{ campo: 'prima_total', antes: '1190000.00', despues: '1428000' }],
    ...extra,
  });

  it('CA-4 · muestra tipo, resumen, cambios, autor y fecha; enlaza la cadena', async () => {
    vi.mocked(api.historialDePoliza).mockResolvedValue([
      entrada({ id: 2, tipo: 'renovacion', etiqueta: 'Renovación', resumen: 'Registró la póliza REN-1', poliza_id: 8, poliza_numero: 'REN-1', cambios: [] }),
      entrada(),
    ]);
    render(
      <MemoryRouter>
        <HistorialTab polizaId={7} />
      </MemoryRouter>,
    );
    const items = await screen.findAllByTestId('historial-item');
    expect(items).toHaveLength(2);
    expect(items[0]).toHaveAttribute('data-tipo', 'renovacion');
    expect(screen.getByRole('link', { name: 'REN-1' })).toHaveAttribute('href', '/polizas/8');
    expect(screen.getByTestId('historial-cambio')).toHaveTextContent('Prima anual: $ 1.190.000 → $ 1.428.000');
    expect(screen.getAllByTestId('historial-autor')[1]).toHaveTextContent(/^15 Jun 2026 · \d{2}:30 · Laura Gómez$/);
  });

  it('CA-5 · no ofrece acciones de editar ni borrar', async () => {
    vi.mocked(api.historialDePoliza).mockResolvedValue([entrada({ usuario: null })]);
    render(
      <MemoryRouter>
        <HistorialTab polizaId={7} />
      </MemoryRouter>,
    );
    await screen.findByTestId('historial-item');
    expect(screen.queryByRole('button')).not.toBeInTheDocument();
    expect(screen.getByTestId('historial-autor')).toHaveTextContent('Sistema');
  });

  it('vacío y error', async () => {
    const { unmount } = render(<MemoryRouter><HistorialTab polizaId={7} /></MemoryRouter>);
    expect(await screen.findByText('Sin eventos registrados')).toBeInTheDocument();
    unmount();
    vi.mocked(api.historialDePoliza).mockRejectedValue(new ApiError(500, { mensaje: 'Falló el servidor' }));
    render(<MemoryRouter><HistorialTab polizaId={7} /></MemoryRouter>);
    expect(await screen.findByText('Falló el servidor')).toBeInTheDocument();
  });

  it('textoDeCambio', () => {
    expect(api.textoDeCambio('saldo', '890000.00')).toBe('$ 890.000');
    expect(api.textoDeCambio('estado', 'Objetado')).toBe('Objetado');
    expect(api.textoDeCambio('estado', null)).toBe('—');
  });
});
