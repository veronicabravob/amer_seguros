/**
 * HU-045 — diálogo «Cancelar póliza»: fecha (hoy por omisión, ni futura ni antes del inicio),
 * motivo del catálogo marcado «Cancelación» y observación obligatoria. El backend vuelve a validar
 * todo; aquí sólo se ayuda a no enviar lo que de seguro rechazará.
 */

import { useState } from 'react';
import { Link } from 'react-router-dom';
import { erroresPorCampo } from '../../api/aseguradoras';
import { hoyIso } from '../../api/emision';
import {
  MAX_OBSERVACION_CANCELACION,
  cancelarPoliza,
  fechaMinimaDeCancelacion,
  motivosDeCancelacion,
  validarCancelacion,
  type EntradaCancelacion,
} from '../../api/polizas';
import { useConsulta } from '../../api/useConsulta';
import { usePuede } from '../../components/auth/permisos';
import Modal from '../../components/ui/Modal';

type Props = {
  polizaId: number;
  numero: string;
  fechaInicio: string;
  onCerrar: () => void;
  /** Tras cancelar: recargar el detalle. */
  onCancelada: () => void;
};

export default function CancelarPolizaDialogo({ polizaId, numero, fechaInicio, onCerrar, onCancelada }: Props) {
  const puede = usePuede();
  const hoy = hoyIso();
  const motivos = useConsulta((signal) => motivosDeCancelacion(signal), []);
  const [entrada, setEntrada] = useState<EntradaCancelacion>({ fecha: hoy, motivo_id: null, observacion: '' });
  const [errores, setErrores] = useState<Record<string, string>>({});
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);
  const sinMotivos = motivos.datos !== null && motivos.datos.length === 0;

  const cambiar = (parcial: Partial<EntradaCancelacion>) => {
    setEntrada((e) => ({ ...e, ...parcial }));
    setErrores((previos) => {
      const siguientes = { ...previos };
      for (const campo of Object.keys(parcial)) delete siguientes[campo];
      return siguientes;
    });
  };

  const guardar = async () => {
    setErrorGeneral(null);
    const locales = validarCancelacion(entrada, fechaInicio, hoy);
    if (Object.keys(locales).length > 0) {
      setErrores(locales);
      return;
    }
    setGuardando(true);
    try {
      await cancelarPoliza(polizaId, { ...entrada, observacion: entrada.observacion.trim() });
      onCancelada();
    } catch (fallo) {
      const porCampo = erroresPorCampo(fallo);
      setErrores(porCampo);
      if (Object.keys(porCampo).length === 0) {
        setErrorGeneral(fallo instanceof Error ? fallo.message : 'No se pudo cancelar la póliza');
      }
      setGuardando(false);
    }
  };

  return (
    <Modal title={`Cancelar póliza ${numero}`} onClose={onCerrar}>
      <div data-testid="cancelar-poliza">
        <p className="hint" style={{ margin: '0 0 12px' }}>
          La póliza quedará Cancelada: sus cuotas pendientes dejan de cobrarse (los pagos se
          conservan) y ya no se podrá renovar ni registrar anexos. Esta acción no se puede deshacer.
        </p>
        {errorGeneral && (
          <div className="login-err" role="alert" data-testid="cancelar-error-general">
            {errorGeneral}
          </div>
        )}
        {sinMotivos && (
          <div className="aviso-wn" role="status" data-testid="cancelar-sin-motivos">
            <span>
              <b>No hay motivos de cancelación configurados.</b>{' '}
              {puede('parametros.gestionar') ? (
                <Link to="/configuracion/motivos" data-testid="link-configurar-motivos">
                  Configúralos en Configuración › Motivos
                </Link>
              ) : (
                <>Pide al administrador que los configure en Configuración › Motivos.</>
              )}
            </span>
          </div>
        )}
        {motivos.error !== null && (
          <div className="hint err" role="alert" data-testid="cancelar-motivos-error">
            No se pudieron consultar los motivos: {motivos.error.message}
          </div>
        )}
        <div className="fgrid">
          <div className="field">
            <label className="lbl" htmlFor="cancelar-fecha">
              Fecha de cancelación <span className="req">*</span>
            </label>
            <input
              id="cancelar-fecha"
              className={`inp${errores.fecha ? ' err' : ''}`}
              type="date"
              min={fechaMinimaDeCancelacion(fechaInicio, hoy)}
              max={hoy}
              value={entrada.fecha}
              onChange={(e) => cambiar({ fecha: e.target.value })}
              aria-invalid={errores.fecha ? true : undefined}
              data-testid="cancelar-fecha"
            />
            {errores.fecha && (
              <span className="hint err" role="alert" data-testid="cancelar-fecha-error">{errores.fecha}</span>
            )}
          </div>
          <div className="field">
            <label className="lbl" htmlFor="cancelar-motivo">
              Motivo <span className="req">*</span>
            </label>
            <select
              id="cancelar-motivo"
              className={`sel${errores.motivo_id ? ' err' : ''}`}
              style={{ height: 42 }}
              value={entrada.motivo_id ?? ''}
              onChange={(e) => cambiar({ motivo_id: e.target.value === '' ? null : Number(e.target.value) })}
              disabled={sinMotivos}
              aria-invalid={errores.motivo_id ? true : undefined}
              data-testid="cancelar-motivo"
            >
              <option value="">{motivos.datos === null ? 'Cargando motivos…' : 'Selecciona un motivo'}</option>
              {(motivos.datos ?? []).map((m) => (
                <option key={m.id} value={m.id}>{m.nombre}</option>
              ))}
            </select>
            {errores.motivo_id && (
              <span className="hint err" role="alert" data-testid="cancelar-motivo-error">{errores.motivo_id}</span>
            )}
          </div>
          <div className="field full">
            <label className="lbl" htmlFor="cancelar-observacion">
              Observación del motivo <span className="req">*</span>
            </label>
            <textarea
              id="cancelar-observacion"
              className={`inp${errores.observacion ? ' err' : ''}`}
              rows={3}
              maxLength={MAX_OBSERVACION_CANCELACION}
              value={entrada.observacion}
              onChange={(e) => cambiar({ observacion: e.target.value })}
              aria-invalid={errores.observacion ? true : undefined}
              data-testid="cancelar-observacion"
            />
            {errores.observacion && (
              <span className="hint err" role="alert" data-testid="cancelar-observacion-error">{errores.observacion}</span>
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
            disabled={guardando || sinMotivos}
            data-testid="btn-confirmar-cancelacion"
          >
            {guardando ? 'Cancelando…' : 'Cancelar póliza'}
          </button>
        </div>
      </div>
    </Modal>
  );
}
