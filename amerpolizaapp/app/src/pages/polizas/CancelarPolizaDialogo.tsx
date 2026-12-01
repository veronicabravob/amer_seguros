/**
 * HU-045 — diálogo «Cancelar póliza»: fecha (hoy por omisión, ni futura ni antes del inicio),
 * motivo del catálogo marcado «Cancelación» y observación obligatoria. Con la fecha, el backend
 * calcula la devolución de prima a prorrata (D7), que se puede ajustar: la aseguradora puede
 * liquidar distinto. El ajuste de comisión sólo para quien tiene `comisiones.ver`.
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
  propuestaCancelacion,
  validarCancelacion,
  type EntradaCancelacion,
} from '../../api/polizas';
import { useConsulta } from '../../api/useConsulta';
import { usePuede } from '../../components/auth/permisos';
import Modal from '../../components/ui/Modal';
import { pesos } from '../../data/helpers';

/** "1.092.191,78" o "1092191.78" → "1092191.78"; vacío → null (toma el sugerido). */
function montoDe(texto: string): string | null {
  const limpio = texto.trim().replace(/[$\s]/g, '');
  if (limpio === '') return null;
  const normal = /,\d{1,2}$/.test(limpio) ? limpio.replace(/\./g, '').replace(',', '.') : limpio.replace(/,/g, '');
  return normal;
}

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
  const veComision = puede('comisiones.ver');
  // D7: devolución sugerida para la fecha elegida (sólo con una fecha válida).
  const fechaValida = validarCancelacion({ ...entrada, motivo_id: 0, observacion: 'x' }, fechaInicio, hoy).fecha === undefined;
  const sugerida = useConsulta(
    (signal) => propuestaCancelacion(polizaId, entrada.fecha, signal),
    [polizaId, entrada.fecha],
    { activa: fechaValida },
  );
  // Vacío = el valor sugerido; lo escrito por la persona manda.
  const [devolucion, setDevolucion] = useState('');
  const [ajuste, setAjuste] = useState('');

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
      await cancelarPoliza(polizaId, {
        ...entrada,
        observacion: entrada.observacion.trim(),
        valor_devolucion: montoDe(devolucion),
        ajuste_comision: veComision ? montoDe(ajuste) : null,
      });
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
          conservan) y ya no se podrá renovar ni registrar anexos. Se puede reactivar después.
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

        {/* HU-045 D7: devolución de prima a prorrata (sin gastos de expedición). */}
        <div className="sum" style={{ marginTop: 14 }} data-testid="cancelar-devolucion" aria-busy={sugerida.cargando || undefined}>
          <div className="sc-hd" style={{ padding: 0, marginBottom: 6 }}>Devolución de prima sugerida</div>
          {sugerida.datos !== null && fechaValida ? (
            <>
              <div className="sum-row">
                <span className="sum-l">Días de vigencia · causados · no causados</span>
                <b data-testid="devolucion-dias">
                  {sugerida.datos.dias_vigencia} · {sugerida.datos.dias_causados} · {sugerida.datos.dias_no_causados}
                </b>
              </div>
              <div className="sum-row">
                <span className="sum-l">Prima neta no causada</span>
                <b className="money" data-testid="devolucion-prima">{pesos(sugerida.datos.prima_neta_no_causada)}</b>
              </div>
              <div className="sum-row">
                <span className="sum-l">IVA correspondiente</span>
                <b className="money" data-testid="devolucion-iva">{pesos(sugerida.datos.iva_no_causado)}</b>
              </div>
              <div className="sum-row">
                <span className="sum-l">Total a devolver (los gastos de expedición no se devuelven)</span>
                <b className="money" data-testid="devolucion-total">{pesos(sugerida.datos.total_devolver)}</b>
              </div>
              {veComision && sugerida.datos.ajuste_comision !== null && (
                <div className="sum-row">
                  <span className="sum-l">Ajuste de comisión sugerido</span>
                  <b className="money" data-testid="devolucion-ajuste-comision">{pesos(sugerida.datos.ajuste_comision)}</b>
                </div>
              )}
            </>
          ) : (
            <p className="hint" style={{ margin: 0 }}>
              {sugerida.error !== null ? sugerida.error.message : 'Elige una fecha válida para calcularla.'}
            </p>
          )}
        </div>
        <div className="fgrid" style={{ marginTop: 12 }}>
          <div className="field">
            <label className="lbl" htmlFor="cancelar-valor-devolucion">Devolución a registrar</label>
            <input
              id="cancelar-valor-devolucion"
              className={`inp money${errores.valor_devolucion ? ' err' : ''}`}
              inputMode="decimal"
              placeholder={sugerida.datos ? pesos(sugerida.datos.total_devolver) : 'La sugerida'}
              value={devolucion}
              onChange={(e) => setDevolucion(e.target.value)}
              aria-describedby="cancelar-devolucion-ayuda"
              data-testid="cancelar-valor-devolucion"
            />
            {errores.valor_devolucion && (
              <span className="hint err" role="alert" data-testid="cancelar-valor-devolucion-error">{errores.valor_devolucion}</span>
            )}
          </div>
          {veComision && (
            <div className="field">
              <label className="lbl" htmlFor="cancelar-ajuste-comision">Ajuste de comisión a registrar</label>
              <input
                id="cancelar-ajuste-comision"
                className={`inp money${errores.ajuste_comision ? ' err' : ''}`}
                inputMode="decimal"
                placeholder={sugerida.datos?.ajuste_comision ? pesos(sugerida.datos.ajuste_comision) : 'El sugerido'}
                value={ajuste}
                onChange={(e) => setAjuste(e.target.value)}
                data-testid="cancelar-ajuste-comision"
              />
              {errores.ajuste_comision && (
                <span className="hint err" role="alert" data-testid="cancelar-ajuste-comision-error">{errores.ajuste_comision}</span>
              )}
            </div>
          )}
        </div>
        <p className="hint" id="cancelar-devolucion-ayuda" style={{ margin: '6px 0 0' }}>
          Déjalo vacío para registrar el valor sugerido; cámbialo si la aseguradora liquida otro valor.
        </p>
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
