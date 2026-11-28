/** HU-024 — barra, confirmación (CA-4), resultado parcial (CA-5) y aviso de pérdida (RN-1). */

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ApiError } from '../../api/client';
import * as lotes from '../../api/lotes';
import { POLIZAS } from '../../data/seleccion';
import BarraAcciones from './BarraAcciones';
import { AvisoSeleccion, ConfirmarLote, ResultadoLoteModal } from './DialogosLote';
import { useAvisoSeleccion, useLote, useSeleccion } from './useSeleccion';

vi.mock('../../api/lotes', () => ({ ejecutarLote: vi.fn() }));

const ACCION = { clave: 'enviar_aviso', etiqueta: 'Enviar aviso', descripcion: 'Sólo a quien lo autorizó.' };
const NUMEROS: Record<number, string> = { 1: 'POL-1', 2: 'POL-2', 3: 'POL-3' };

/** Un listado mínimo que usa los tres hooks como lo hacen las páginas. */
function Listado({ alTerminar = () => {} }: { alTerminar?: () => void }) {
  const ids = [1, 2, 3];
  const seleccion = useSeleccion(ids);
  const aviso = useAvisoSeleccion(seleccion.cantidad, seleccion.limpiar);
  const lote = useLote('polizas', alTerminar);
  const [pagina, setPagina] = useState(1);
  return (
    <>
      <p data-testid="pagina">página {pagina}</p>
      <input
        type="checkbox"
        aria-label="todas"
        checked={seleccion.todas}
        onChange={(e) => seleccion.marcarPagina(e.target.checked)}
      />
      {ids.map((id) => (
        <input
          key={id}
          type="checkbox"
          aria-label={`fila ${id}`}
          checked={seleccion.marcada(id)}
          onChange={() => seleccion.alternar(id)}
        />
      ))}
      <button type="button" onClick={() => aviso.proteger(() => setPagina((n) => n + 1))}>
        siguiente
      </button>
      <BarraAcciones cantidad={seleccion.cantidad} todas={seleccion.todas} sustantivo={POLIZAS} onLimpiar={seleccion.limpiar}>
        <button type="button" onClick={() => lote.pedirConfirmacion(ACCION, seleccion.ids())}>
          accion
        </button>
      </BarraAcciones>
      {aviso.abierto && (
        <AvisoSeleccion cantidad={seleccion.cantidad} sustantivo={POLIZAS} onSeguir={aviso.seguir} onConservar={aviso.conservar} />
      )}
      {lote.accion && (
        <ConfirmarLote
          accion={lote.accion}
          cantidad={lote.cantidad}
          sustantivo={POLIZAS}
          enviando={lote.enviando}
          error={lote.error}
          onConfirmar={lote.confirmar}
          onCancelar={lote.cancelar}
        />
      )}
      {lote.resultado && (
        <ResultadoLoteModal
          resultado={lote.resultado}
          sustantivo={POLIZAS}
          nombreDe={(id) => NUMEROS[id]}
          onCerrar={lote.cerrarResultado}
        />
      )}
    </>
  );
}

beforeEach(() => {
  vi.mocked(lotes.ejecutarLote).mockReset();
});

describe('HU-024 · barra de acciones', () => {
  it('CA-1 · aparece con el conteo al marcar filas', async () => {
    const u = userEvent.setup();
    render(<Listado />);
    expect(screen.queryByTestId('bulkbar')).not.toBeInTheDocument();
    await u.click(screen.getByLabelText('fila 1'));
    await u.click(screen.getByLabelText('fila 3'));
    expect(screen.getByTestId('bulk-conteo')).toHaveTextContent('2 seleccionadas');
    expect(screen.queryByTestId('bulk-todas')).not.toBeInTheDocument();
  });

  it('CA-2 · el encabezado marca la página e indica que son todas', async () => {
    const u = userEvent.setup();
    render(<Listado />);
    await u.click(screen.getByLabelText('todas'));
    expect(screen.getByTestId('bulk-conteo')).toHaveTextContent('3 seleccionadas · todas las de esta página');
    await u.click(screen.getByLabelText('todas'));
    expect(screen.queryByTestId('bulkbar')).not.toBeInTheDocument();
  });

  it('CA-3 · "Limpiar" vacía la selección y oculta la barra', async () => {
    const u = userEvent.setup();
    render(<Listado />);
    await u.click(screen.getByLabelText('todas'));
    await u.click(screen.getByTestId('bulk-limpiar'));
    expect(screen.queryByTestId('bulkbar')).not.toBeInTheDocument();
    expect(screen.getByLabelText('fila 1')).not.toBeChecked();
  });
});

describe('HU-024 · CA-4 confirmación', () => {
  it('muestra la acción y cuántos registros afecta; cancelar no envía nada', async () => {
    const u = userEvent.setup();
    render(<Listado />);
    await u.click(screen.getByLabelText('fila 1'));
    await u.click(screen.getByLabelText('fila 2'));
    await u.click(screen.getByText('accion'));

    expect(screen.getByTestId('confirmar-lote-texto')).toHaveTextContent(
      'Se aplicará «Enviar aviso» a 2 pólizas. Sólo a quien lo autorizó.',
    );
    expect(screen.getByTestId('btn-confirmar-lote')).toHaveTextContent('Enviar aviso (2)');
    await u.click(screen.getByTestId('btn-cancelar-lote'));
    expect(screen.queryByTestId('confirmar-lote')).not.toBeInTheDocument();
    expect(lotes.ejecutarLote).not.toHaveBeenCalled();
  });

  it('al confirmar envía los ids y muestra el resultado parcial (CA-5)', async () => {
    const u = userEvent.setup();
    const alTerminar = vi.fn();
    vi.mocked(lotes.ejecutarLote).mockResolvedValue({
      lote: 'abc',
      accion: 'enviar_aviso',
      etiqueta: 'Enviar aviso',
      total: 3,
      procesados: 2,
      fallidos: 1,
      resultados: [
        { id: 1, ok: true, motivo: null },
        { id: 2, ok: false, motivo: 'El cliente no autorizó el tratamiento de datos' },
        { id: 3, ok: true, motivo: null },
      ],
    });
    render(<Listado alTerminar={alTerminar} />);
    await u.click(screen.getByLabelText('todas'));
    await u.click(screen.getByText('accion'));
    await u.click(screen.getByTestId('btn-confirmar-lote'));

    expect(lotes.ejecutarLote).toHaveBeenCalledWith('polizas', 'enviar_aviso', [1, 2, 3]);
    expect(await screen.findByTestId('resultado-resumen')).toHaveTextContent('2 procesadas · 1 no procesada');
    expect(screen.getByTestId('resultado-fallo')).toHaveTextContent(
      'POL-2: El cliente no autorizó el tratamiento de datos',
    );
    expect(alTerminar).toHaveBeenCalledTimes(1);
    expect(screen.queryByTestId('confirmar-lote')).not.toBeInTheDocument();
    await u.click(screen.getByTestId('btn-cerrar-resultado'));
    expect(screen.queryByTestId('resultado-lote')).not.toBeInTheDocument();
  });

  it('un error del API (p. ej. 403) se muestra en la confirmación', async () => {
    const u = userEvent.setup();
    vi.mocked(lotes.ejecutarLote).mockRejectedValue(
      new ApiError(403, { codigo: 'sin_permiso', mensaje: 'Tu rol no tiene permiso para esta operación' }),
    );
    render(<Listado />);
    await u.click(screen.getByLabelText('fila 1'));
    await u.click(screen.getByText('accion'));
    await u.click(screen.getByTestId('btn-confirmar-lote'));
    expect(await screen.findByTestId('confirmar-lote-error')).toHaveTextContent('Tu rol no tiene permiso');
  });

  it('un fallo que no es del API da un mensaje genérico', async () => {
    const u = userEvent.setup();
    vi.mocked(lotes.ejecutarLote).mockRejectedValue(new Error('x'));
    render(<Listado />);
    await u.click(screen.getByLabelText('fila 1'));
    await u.click(screen.getByText('accion'));
    await u.click(screen.getByTestId('btn-confirmar-lote'));
    expect(await screen.findByTestId('confirmar-lote-error')).toHaveTextContent('No se pudo completar la acción');
  });

  it('mientras procesa el botón se deshabilita y cancelar no cierra', async () => {
    const u = userEvent.setup();
    let resolver: (v: lotes.ResultadoLote) => void = () => {};
    vi.mocked(lotes.ejecutarLote).mockReturnValue(new Promise((r) => (resolver = r)));
    render(<Listado />);
    await u.click(screen.getByLabelText('fila 1'));
    await u.click(screen.getByText('accion'));
    await u.click(screen.getByTestId('btn-confirmar-lote'));
    expect(screen.getByTestId('btn-confirmar-lote')).toBeDisabled();
    expect(screen.getByTestId('btn-confirmar-lote')).toHaveTextContent('Procesando…');
    await u.click(screen.getByTestId('btn-cancelar-lote'));
    expect(screen.getByTestId('confirmar-lote')).toBeInTheDocument();
    resolver({ lote: 'x', accion: 'a', etiqueta: 'Enviar aviso', total: 1, procesados: 1, fallidos: 0, resultados: [{ id: 1, ok: true, motivo: null }] });
    expect(await screen.findByTestId('resultado-resumen')).toHaveTextContent('1 póliza procesada');
  });
});

describe('HU-024 · RN-1 aviso antes de perder la selección', () => {
  it('sin selección el cambio se aplica de inmediato', async () => {
    const u = userEvent.setup();
    render(<Listado />);
    await u.click(screen.getByText('siguiente'));
    expect(screen.getByTestId('pagina')).toHaveTextContent('página 2');
    expect(screen.queryByTestId('aviso-seleccion')).not.toBeInTheDocument();
  });

  it('con selección avisa; conservar no cambia nada y seguir aplica y vacía', async () => {
    const u = userEvent.setup();
    render(<Listado />);
    await u.click(screen.getByLabelText('fila 2'));
    await u.click(screen.getByText('siguiente'));

    expect(screen.getByTestId('aviso-seleccion')).toHaveTextContent('borra la selección de 1 póliza');
    await u.click(screen.getByTestId('btn-conservar-seleccion'));
    expect(screen.getByTestId('pagina')).toHaveTextContent('página 1');
    expect(screen.getByLabelText('fila 2')).toBeChecked();

    await u.click(screen.getByText('siguiente'));
    await u.click(screen.getByTestId('btn-seguir-sin-seleccion'));
    await waitFor(() => expect(screen.getByTestId('pagina')).toHaveTextContent('página 2'));
    expect(screen.getByLabelText('fila 2')).not.toBeChecked();
    expect(screen.queryByTestId('bulkbar')).not.toBeInTheDocument();
  });
});
