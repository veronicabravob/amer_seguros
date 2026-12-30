/**
 * HU-060 CA-4b — n.º de recibo de la aseguradora de una cuota: cambia cada mes, cartera lo escribe
 * cuando la aseguradora lo genera. Se usa en Por cobrar y en la cartera de la póliza.
 */

import { useState } from 'react';
import { cambiarReciboCuota } from '../../api/cobros';

type Props = {
  cuotaId: number;
  numero: string;
  /** Con `cobros.registrar` se puede editar. */
  editable: boolean;
  onGuardado: (numero: string) => void;
};

export default function ReciboCuota({ cuotaId, numero, editable, onGuardado }: Props) {
  const [editando, setEditando] = useState(false);
  const [valor, setValor] = useState(numero);
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function guardar() {
    setGuardando(true);
    setError(null);
    try {
      const r = await cambiarReciboCuota(cuotaId, valor);
      setEditando(false);
      onGuardado(r.numero_recibo_aseguradora);
    } catch (fallo) {
      setError(fallo instanceof Error ? fallo.message : 'No se pudo guardar el recibo');
    } finally {
      setGuardando(false);
    }
  }

  if (editando) {
    return (
      <span
        style={{ display: 'inline-flex', gap: 6, alignItems: 'center', flexWrap: 'wrap' }}
        onClick={(e) => e.stopPropagation()}
      >
        <input
          className="inp mono"
          style={{ height: 30, width: 120 }}
          maxLength={40}
          aria-label="N.º de recibo de la aseguradora"
          placeholder="N.º de recibo"
          value={valor}
          autoFocus
          onChange={(e) => setValor(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') void guardar();
            if (e.key === 'Escape') setEditando(false);
          }}
          data-testid="campo-recibo"
        />
        <button className="btn btn-pri btn-sm" type="button" onClick={guardar} disabled={guardando} data-testid="btn-guardar-recibo">
          {guardando ? 'Guardando…' : 'Guardar'}
        </button>
        <button className="btn btn-sm" type="button" onClick={() => setEditando(false)}>
          Cancelar
        </button>
        {error !== null && (
          <span className="hint err" role="alert" data-testid="error-recibo">
            {error}
          </span>
        )}
      </span>
    );
  }

  return (
    <span style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }}>
      <span className="mono" data-testid="cuota-recibo">{numero || '—'}</span>
      {editable && (
        <button
          className="actbtn"
          type="button"
          title={numero ? 'Cambiar el n.º de recibo de la aseguradora' : 'Escribir el n.º de recibo de la aseguradora'}
          aria-label={numero ? 'Cambiar el n.º de recibo de la aseguradora' : 'Escribir el n.º de recibo de la aseguradora'}
          onClick={(e) => {
            e.stopPropagation();
            setValor(numero);
            setEditando(true);
          }}
          data-testid="btn-recibo"
        >
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
            <path d="M12 20h9" />
            <path d="M16.5 3.5a2.1 2.1 0 013 3L7 19l-4 1 1-4z" />
          </svg>
        </button>
      )}
    </span>
  );
}
