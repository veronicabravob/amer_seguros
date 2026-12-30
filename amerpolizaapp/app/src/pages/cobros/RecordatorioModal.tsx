/**
 * HU-060 CA-4 a CA-9 — recordatorio de pago por WhatsApp.
 *
 * Muestra el mensaje armado por el servidor (valor, fecha, recibo y link de la aseguradora), sus
 * avisos (sin link, sin teléfono) y, si el cliente no autorizó los avisos de cobro, el bloqueo.
 * «Enviar por WhatsApp» registra el envío (RN-2: si ya se envió pide confirmación) y abre WhatsApp
 * con el chat del cliente y el texto ya escrito; la persona sólo pulsa enviar.
 */

import { useState } from 'react';
import { ApiError } from '../../api/client';
import {
  PLANTILLAS_CUOTA,
  recordatorioDeCliente,
  recordatorioDeCuota,
  registrarRecordatorio,
  diaLocal,
  type ClavePlantilla,
} from '../../api/cobros';
import { useConsulta } from '../../api/useConsulta';
import Modal from '../../components/ui/Modal';
import { AvisoError } from '../config/CatalogoSimple';

export type DestinoRecordatorio =
  | { tipo: 'cuota'; cuotaId: number; titulo: string }
  | { tipo: 'cliente'; clienteId: number; titulo: string; dias?: number };

type Props = {
  destino: DestinoRecordatorio;
  onCerrar: () => void;
  /** El envío quedó registrado y WhatsApp se abrió. */
  onEnviado: () => void;
};

export default function RecordatorioModal({ destino, onCerrar, onEnviado }: Props) {
  // Sin elegir: el servidor decide (riesgo de cancelación si la cuota venció).
  const [plantilla, setPlantilla] = useState<ClavePlantilla | undefined>(undefined);
  const [confirmar, setConfirmar] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copiado, setCopiado] = useState(false);

  const clave = destino.tipo === 'cuota' ? `c${destino.cuotaId}` : `p${destino.clienteId}`;
  const { datos, error: errorCarga } = useConsulta(
    (signal) =>
      destino.tipo === 'cuota'
        ? recordatorioDeCuota(destino.cuotaId, plantilla, signal)
        : recordatorioDeCliente(destino.clienteId, destino.dias, signal),
    [clave, plantilla ?? ''],
  );

  async function enviar(repetir: boolean) {
    if (datos === null) return;
    setEnviando(true);
    setError(null);
    try {
      await registrarRecordatorio(datos.cuotas, datos.plantilla, repetir);
      window.open(datos.enlace_whatsapp, '_blank', 'noopener');
      onEnviado();
    } catch (fallo) {
      if (fallo instanceof ApiError && fallo.codigo === 'ya_enviado') {
        setConfirmar(fallo.message);
      } else {
        setError(fallo instanceof Error ? fallo.message : 'No se pudo registrar el recordatorio');
      }
    } finally {
      setEnviando(false);
    }
  }

  async function copiar() {
    if (datos === null) return;
    try {
      await navigator.clipboard.writeText(datos.texto);
      setCopiado(true);
    } catch {
      setError('No se pudo copiar el texto');
    }
  }

  return (
    <Modal title={destino.titulo} onClose={onCerrar}>
      {errorCarga !== null ? (
        <AvisoError mensaje={errorCarga.message} testid="recordatorio-error" />
      ) : datos === null ? (
        <div className="empty" role="status">Armando el mensaje…</div>
      ) : (
        <div data-testid="recordatorio">
          {error !== null && <AvisoError mensaje={error} testid="recordatorio-error" />}
          {destino.tipo === 'cuota' && (
            <div className="field" style={{ marginBottom: 10 }}>
              <label className="lbl" htmlFor="recordatorio-plantilla">Mensaje</label>
              <select
                id="recordatorio-plantilla"
                className="sel"
                style={{ height: 42 }}
                value={datos.plantilla}
                onChange={(e) => {
                  setPlantilla(e.target.value as ClavePlantilla);
                  setConfirmar(null);
                  setCopiado(false);
                }}
                data-testid="recordatorio-plantilla"
              >
                {PLANTILLAS_CUOTA.map((p) => (
                  <option key={p.valor} value={p.valor}>{p.texto}</option>
                ))}
              </select>
            </div>
          )}
          <div
            className="mono"
            style={{
              whiteSpace: 'pre-wrap',
              fontSize: 13,
              lineHeight: 1.5,
              border: '1px solid var(--line)',
              borderRadius: 10,
              background: 'var(--bg)',
              padding: '12px 14px',
              maxHeight: 320,
              overflowY: 'auto',
            }}
            data-testid="recordatorio-texto"
          >
            {datos.texto}
          </div>
          <div style={{ marginTop: 8, display: 'flex', flexDirection: 'column', gap: 4 }}>
            {datos.telefono !== '' && (
              <span className="hint" data-testid="recordatorio-telefono">WhatsApp: +{datos.telefono}</span>
            )}
            {datos.avisos.map((a) => (
              <span key={a} className="hint" style={{ color: 'var(--amb)' }} data-testid="recordatorio-aviso">
                {a}
              </span>
            ))}
            {datos.enviado_en !== null && (
              <span className="hint" data-testid="recordatorio-enviado">
                Ya enviado el {diaLocal(datos.enviado_en)}
              </span>
            )}
            {datos.bloqueo !== null && (
              <span className="hint err" role="alert" data-testid="recordatorio-bloqueo">{datos.bloqueo}</span>
            )}
          </div>
          {confirmar !== null ? (
            <div style={{ marginTop: 14 }} data-testid="recordatorio-confirmar">
              <p style={{ margin: '0 0 10px', fontSize: 13.5 }}>{confirmar}</p>
              <div style={{ display: 'flex', gap: 10 }}>
                <button className="btn" style={{ flex: 1 }} type="button" onClick={() => setConfirmar(null)}>
                  No
                </button>
                <button
                  className="btn btn-pri"
                  style={{ flex: 2, justifyContent: 'center' }}
                  type="button"
                  disabled={enviando}
                  onClick={() => enviar(true)}
                  data-testid="btn-confirmar-reenvio"
                >
                  {enviando ? 'Registrando…' : 'Sí, enviarlo otra vez'}
                </button>
              </div>
            </div>
          ) : (
            <div style={{ display: 'flex', gap: 10, marginTop: 14 }}>
              <button className="btn" style={{ flex: 1 }} type="button" onClick={copiar} data-testid="btn-copiar-recordatorio">
                {copiado ? 'Copiado' : 'Copiar texto'}
              </button>
              <button
                className="btn btn-pri"
                style={{ flex: 2, justifyContent: 'center' }}
                type="button"
                disabled={enviando || datos.bloqueo !== null}
                title={datos.bloqueo ?? undefined}
                onClick={() => enviar(false)}
                data-testid="btn-enviar-whatsapp"
              >
                {enviando ? 'Registrando…' : 'Enviar por WhatsApp'}
              </button>
            </div>
          )}
        </div>
      )}
    </Modal>
  );
}
