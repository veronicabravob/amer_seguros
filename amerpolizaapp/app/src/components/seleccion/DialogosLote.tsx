/** Diálogos de la selección múltiple (HU-024 CA-4, CA-5 y RN-1). Reutilizan `Modal`. */

import Modal from '../ui/Modal';
import { cantidad as textoCantidad, resumirResultado, type Sustantivo } from '../../data/seleccion';
import type { ResultadoLote } from '../../api/lotes';
import type { AccionDeLote } from './useSeleccion';

const FILA_BOTONES = { display: 'flex', gap: 10, marginTop: 16 } as const;
const BOTON_PRINCIPAL = { flex: 1, justifyContent: 'center' } as const;

/** CA-4: confirmación con la acción y cuántos registros se verán afectados. */
export function ConfirmarLote({
  accion,
  cantidad,
  sustantivo,
  enviando,
  error,
  onConfirmar,
  onCancelar,
}: {
  accion: AccionDeLote;
  cantidad: number;
  sustantivo: Sustantivo;
  enviando: boolean;
  error: string | null;
  onConfirmar: () => void;
  onCancelar: () => void;
}) {
  return (
    <Modal title={accion.etiqueta} onClose={onCancelar}>
      <div data-testid="confirmar-lote">
        {error !== null && (
          <div className="login-err" role="alert" data-testid="confirmar-lote-error">
            {error}
          </div>
        )}
        <p style={{ fontSize: 13.5, color: 'var(--ink2)' }} data-testid="confirmar-lote-texto">
          Se aplicará «{accion.etiqueta}» a <b>{textoCantidad(cantidad, sustantivo)}</b>.
          {accion.descripcion ? ` ${accion.descripcion}` : ''}
        </p>
        <div style={FILA_BOTONES}>
          <button className="btn" style={{ flex: 1 }} type="button" onClick={onCancelar} data-testid="btn-cancelar-lote">
            Cancelar
          </button>
          <button
            className="btn btn-pri"
            style={BOTON_PRINCIPAL}
            type="button"
            onClick={onConfirmar}
            disabled={enviando}
            data-testid="btn-confirmar-lote"
          >
            {enviando ? 'Procesando…' : `${accion.etiqueta} (${cantidad})`}
          </button>
        </div>
      </div>
    </Modal>
  );
}

/** CA-5: cuántos se procesaron, cuántos no y el motivo de cada fallo. */
export function ResultadoLoteModal({
  resultado,
  sustantivo,
  nombreDe,
  onCerrar,
}: {
  resultado: ResultadoLote;
  sustantivo: Sustantivo;
  nombreDe?: (id: number) => string | undefined;
  onCerrar: () => void;
}) {
  const resumen = resumirResultado(resultado.resultados, sustantivo, nombreDe);
  return (
    <Modal title={`Resultado: ${resultado.etiqueta}`} onClose={onCerrar}>
      <div data-testid="resultado-lote">
        <p style={{ fontSize: 13.5, fontWeight: 600 }} data-testid="resultado-resumen">
          {resumen.texto}
        </p>
        {resumen.fallos.map((f) => (
          <div className="hint err" key={f.id} style={{ fontSize: 12.5, marginTop: 6 }} data-testid="resultado-fallo">
            {f.nombre}: {f.motivo}
          </div>
        ))}
        <div style={FILA_BOTONES}>
          <button className="btn btn-pri" style={BOTON_PRINCIPAL} type="button" onClick={onCerrar} data-testid="btn-cerrar-resultado">
            Entendido
          </button>
        </div>
      </div>
    </Modal>
  );
}

/** RN-1: aviso antes de perder la selección al cambiar de filtro o de página. */
export function AvisoSeleccion({
  cantidad,
  sustantivo,
  onSeguir,
  onConservar,
}: {
  cantidad: number;
  sustantivo: Sustantivo;
  onSeguir: () => void;
  onConservar: () => void;
}) {
  return (
    <Modal title="Se perderá la selección" onClose={onConservar}>
      <div data-testid="aviso-seleccion">
        <p style={{ fontSize: 13.5, color: 'var(--ink2)' }}>
          Cambiar de filtro o de página borra la selección de <b>{textoCantidad(cantidad, sustantivo)}</b>.
        </p>
        <div style={FILA_BOTONES}>
          <button className="btn" style={{ flex: 1 }} type="button" onClick={onConservar} data-testid="btn-conservar-seleccion">
            Conservar la selección
          </button>
          <button className="btn btn-pri" style={BOTON_PRINCIPAL} type="button" onClick={onSeguir} data-testid="btn-seguir-sin-seleccion">
            Seguir sin la selección
          </button>
        </div>
      </div>
    </Modal>
  );
}
