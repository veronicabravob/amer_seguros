/**
 * HU-045 D8 — diálogo «Reactivar póliza»: fecha (hoy por omisión, ni futura ni antes de la
 * cancelación) y observación obligatoria. La póliza vuelve a Vigente, sus cuotas pendientes vuelven
 * a cobrarse y la cancelación queda en el historial con su devolución anulada.
 */

import { useState } from 'react';
import { erroresPorCampo } from '../../api/aseguradoras';
import { hoyIso } from '../../api/emision';
import { MAX_OBSERVACION_CANCELACION, reactivarPoliza, type EntradaReactivacion } from '../../api/polizas';
import Modal from '../../components/ui/Modal';

type Props = {
  polizaId: number;
  numero: string;
  /** Fecha de la cancelación vigente (mínimo de la reactivación), si la hay. */
  fechaCancelacion: string | null;
  onCerrar: () => void;
  onReactivada: () => void;
};

export default function ReactivarPolizaDialogo({ polizaId, numero, fechaCancelacion, onCerrar, onReactivada }: Props) {
  const hoy = hoyIso();
  const [entrada, setEntrada] = useState<EntradaReactivacion>({ fecha: hoy, observacion: '' });
  const [errores, setErrores] = useState<Record<string, string>>({});
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);

  const guardar = async () => {
    setErrorGeneral(null);
    const locales: Record<string, string> = {};
    if (entrada.fecha === '' || entrada.fecha > hoy) locales.fecha = 'La fecha de reactivación no puede ser futura';
    else if (fechaCancelacion !== null && entrada.fecha < fechaCancelacion) {
      locales.fecha = 'La fecha de reactivación no puede ser anterior a la cancelación';
    }
    if (entrada.observacion.trim() === '') locales.observacion = 'Escribe por qué se reactiva la póliza';
    if (Object.keys(locales).length > 0) {
      setErrores(locales);
      return;
    }
    setGuardando(true);
    try {
      await reactivarPoliza(polizaId, { ...entrada, observacion: entrada.observacion.trim() });
      onReactivada();
    } catch (fallo) {
      const porCampo = erroresPorCampo(fallo);
      setErrores(porCampo);
      if (Object.keys(porCampo).length === 0) {
        setErrorGeneral(fallo instanceof Error ? fallo.message : 'No se pudo reactivar la póliza');
      }
      setGuardando(false);
    }
  };

  return (
    <Modal title={`Reactivar póliza ${numero}`} onClose={onCerrar}>
      <div data-testid="reactivar-poliza">
        <p className="hint" style={{ margin: '0 0 12px' }}>
          La póliza vuelve a Vigente y sus cuotas pendientes vuelven a cobrarse. La cancelación queda
          en el historial y su devolución de prima se da por anulada.
        </p>
        {errorGeneral && (
          <div className="login-err" role="alert" data-testid="reactivar-error-general">
            {errorGeneral}
          </div>
        )}
        <div className="fgrid">
          <div className="field">
            <label className="lbl" htmlFor="reactivar-fecha">
              Fecha de reactivación <span className="req">*</span>
            </label>
            <input
              id="reactivar-fecha"
              className={`inp${errores.fecha ? ' err' : ''}`}
              type="date"
              min={fechaCancelacion ?? undefined}
              max={hoy}
              value={entrada.fecha}
              onChange={(e) => setEntrada((v) => ({ ...v, fecha: e.target.value }))}
              data-testid="reactivar-fecha"
            />
            {errores.fecha && (
              <span className="hint err" role="alert" data-testid="reactivar-fecha-error">{errores.fecha}</span>
            )}
          </div>
          <div className="field full">
            <label className="lbl" htmlFor="reactivar-observacion">
              Observación <span className="req">*</span>
            </label>
            <textarea
              id="reactivar-observacion"
              className={`inp${errores.observacion ? ' err' : ''}`}
              rows={3}
              maxLength={MAX_OBSERVACION_CANCELACION}
              placeholder="Ej. El cliente pagó y la aseguradora reactivó la póliza"
              value={entrada.observacion}
              onChange={(e) => setEntrada((v) => ({ ...v, observacion: e.target.value }))}
              data-testid="reactivar-observacion"
            />
            {errores.observacion && (
              <span className="hint err" role="alert" data-testid="reactivar-observacion-error">{errores.observacion}</span>
            )}
          </div>
        </div>
        <div style={{ display: 'flex', gap: 10, marginTop: 14 }}>
          <button className="btn" style={{ flex: 1 }} type="button" onClick={onCerrar}>
            Volver
          </button>
          <button
            className="btn btn-pri"
            style={{ flex: 2, justifyContent: 'center' }}
            type="button"
            onClick={guardar}
            disabled={guardando}
            data-testid="btn-confirmar-reactivacion"
          >
            {guardando ? 'Reactivando…' : 'Reactivar póliza'}
          </button>
        </div>
      </div>
    </Modal>
  );
}
