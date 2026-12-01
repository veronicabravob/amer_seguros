/**
 * HU-044 D4 — observaciones de la póliza en su detalle: se leen siempre y las edita quien puede
 * editar la póliza. Cada cambio queda en el historial (el backend escribe la bitácora).
 */

import { useState } from 'react';
import { erroresPorCampo } from '../../api/aseguradoras';
import { MAX_OBSERVACIONES } from '../../api/emision';
import { editarObservaciones } from '../../api/polizas';

type Props = {
  polizaId: number;
  observaciones: string;
  puedeEditar: boolean;
  /** Tras guardar: recargar el detalle. */
  alCambiar: () => void;
};

export default function ObservacionesPoliza({ polizaId, observaciones, puedeEditar, alCambiar }: Props) {
  const [editando, setEditando] = useState(false);
  const [texto, setTexto] = useState(observaciones);
  const [error, setError] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);

  const abrir = () => {
    setTexto(observaciones);
    setError(null);
    setEditando(true);
  };

  const guardar = async () => {
    setGuardando(true);
    setError(null);
    try {
      await editarObservaciones(polizaId, texto);
      setEditando(false);
      alCambiar();
    } catch (fallo) {
      const porCampo = erroresPorCampo(fallo);
      setError(porCampo.observaciones ?? (fallo instanceof Error ? fallo.message : 'No se pudieron guardar las observaciones'));
    } finally {
      setGuardando(false);
    }
  };

  return (
    <div className="card" data-testid="poliza-observaciones">
      <div className="sc-hd" style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
        <span style={{ flex: 1 }}>Observaciones</span>
        {puedeEditar && !editando && (
          <button className="btn btn-sm" type="button" onClick={abrir} data-testid="btn-editar-observaciones">
            Editar
          </button>
        )}
      </div>
      <div style={{ padding: '4px 20px 18px' }}>
        {editando ? (
          <>
            <label className="lbl" htmlFor="observaciones-poliza">Observaciones de la póliza</label>
            <textarea
              id="observaciones-poliza"
              className="inp"
              rows={4}
              maxLength={MAX_OBSERVACIONES}
              value={texto}
              onChange={(e) => setTexto(e.target.value)}
              aria-invalid={error !== null || undefined}
              data-testid="campo-observaciones-poliza"
            />
            {error !== null && (
              <span className="hint err" role="alert" data-testid="observaciones-error">{error}</span>
            )}
            <div style={{ display: 'flex', gap: 10, marginTop: 10, justifyContent: 'flex-end' }}>
              <button className="btn btn-sm" type="button" onClick={() => setEditando(false)}>
                Cancelar
              </button>
              <button
                className="btn btn-pri btn-sm"
                type="button"
                onClick={guardar}
                disabled={guardando}
                data-testid="btn-guardar-observaciones"
              >
                {guardando ? 'Guardando…' : 'Guardar'}
              </button>
            </div>
          </>
        ) : (
          <p
            className={observaciones ? undefined : 'hint'}
            style={{ margin: 0, whiteSpace: 'pre-wrap', fontSize: 13 }}
            data-testid="poliza-observaciones-texto"
          >
            {observaciones || 'Sin observaciones'}
          </p>
        )}
      </div>
    </div>
  );
}
