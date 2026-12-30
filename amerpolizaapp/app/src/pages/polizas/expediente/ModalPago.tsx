/** HU-033 D6 y HU-034 — registrar un pago de la póliza (pestaña Cobros y, desde HU-060, Por cobrar). */

import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  erroresDe,
  fechaIso,
  hoyIso,
  MEDIOS_PAGO,
  montoDeEntrada,
  RECIBIDO_POR,
  registrarPago,
  SIN_ERRORES,
  type CuotaCartera,
  type EntradaPago,
  type ErroresFormulario,
  type PagoCobro,
} from '../../../api/expediente';
import Modal from '../../../components/ui/Modal';
import { pesos } from '../../../data/helpers';
import { AvisoError, ErrorCampo, PieModal } from './comun';

type PropsPago = {
  polizaId: number;
  saldo: string;
  cuotas: CuotaCartera[];
  onCerrar: () => void;
  onListo: () => void;
  /** HU-034: el pago quedó registrado con recibo; la cartera se recarga y el modal lo ofrece. */
  onRegistrado: () => void;
  /** HU-060 CA-3: la cuota ya elegida (desde Por cobrar). */
  cuotaInicial?: number | null;
};

export default function ModalPago({ polizaId, saldo, cuotas, onCerrar, onListo, onRegistrado, cuotaInicial = null }: PropsPago) {
  const [valor, setValor] = useState('');
  const [fecha, setFecha] = useState(hoyIso());
  const [referencia, setReferencia] = useState('');
  // HU-033 D6: preselección del caso común (AMER, transferencia, cuotas más antiguas).
  const [recibidoPor, setRecibidoPor] = useState<EntradaPago['recibido_por']>('amer');
  const [medio, setMedio] = useState('transferencia');
  const [cuotaId, setCuotaId] = useState<number | null>(cuotaInicial);
  const [errores, setErrores] = useState<ErroresFormulario>(SIN_ERRORES);
  const [guardando, setGuardando] = useState(false);
  const [registrado, setRegistrado] = useState<PagoCobro | null>(null);
  const conSaldo = cuotas.filter((c) => Number(c.saldo) > 0);

  async function guardar() {
    setGuardando(true);
    setErrores(SIN_ERRORES);
    try {
      const pago = await registrarPago(polizaId, {
        valor: montoDeEntrada(valor),
        fecha,
        referencia,
        recibido_por: recibidoPor,
        medio,
        cuota_id: cuotaId,
      });
      // HU-034 CA-1: recibido por AMER → se ofrece el recibo emitido; si no (CA-2), se cierra.
      if (pago.recibo_id) {
        setRegistrado(pago);
        onRegistrado();
      } else {
        onListo();
      }
    } catch (fallo) {
      setErrores(erroresDe(fallo));
    } finally {
      setGuardando(false);
    }
  }

  if (registrado !== null && registrado.recibo_id) {
    return (
      <Modal title="Pago registrado" onClose={onListo}>
        <div data-testid="pago-recibo">
          <p style={{ margin: '0 0 6px', fontSize: 13.5 }}>
            Se registró el pago de <b className="money">{pesos(registrado.valor)}</b> y se emitió el recibo de caja{' '}
            <b className="mono" data-testid="pago-recibo-numero">{registrado.recibo_numero}</b>.
          </p>
          <p className="hint" style={{ margin: 0 }}>Entra al cuadre de caja de tu sede.</p>
        </div>
        <div style={{ display: 'flex', gap: 10, marginTop: 14 }}>
          <button className="btn" style={{ flex: 1 }} type="button" onClick={onListo} data-testid="pago-recibo-cerrar">
            Cerrar
          </button>
          <Link
            to={`/cobros/recibos/${registrado.recibo_id}`}
            className="btn btn-pri"
            style={{ flex: 2, justifyContent: 'center' }}
            data-testid="pago-recibo-ver"
          >
            Ver e imprimir recibo
          </Link>
        </div>
      </Modal>
    );
  }

  const e = errores.campos;
  return (
    <Modal title="Registrar pago" onClose={onCerrar}>
      {errores.general !== null && <AvisoError mensaje={errores.general} testid="pago-error" />}
      <p className="hint" style={{ marginBottom: 10 }}>Saldo pendiente: <b className="money">{pesos(saldo)}</b></p>
      <div className="fgrid">
        <div className="field">
          <label className="lbl" htmlFor="pago-valor">Valor <span className="req">*</span></label>
          <input
            id="pago-valor"
            className="inp money"
            inputMode="decimal"
            value={valor}
            onChange={(ev) => setValor(ev.target.value)}
            aria-invalid={e.valor !== undefined}
            aria-describedby={e.valor !== undefined ? 'pago-valor-error' : undefined}
            data-testid="pago-valor"
          />
          <ErrorCampo id="pago-valor" mensaje={e.valor} />
        </div>
        <div className="field">
          <label className="lbl" htmlFor="pago-fecha">Fecha del pago <span className="req">*</span></label>
          <input
            id="pago-fecha"
            className="inp"
            type="date"
            max={hoyIso()}
            value={fecha}
            onChange={(ev) => setFecha(ev.target.value)}
            aria-invalid={e.fecha !== undefined}
            aria-describedby={e.fecha !== undefined ? 'pago-fecha-error' : undefined}
            data-testid="pago-fecha"
          />
          <ErrorCampo id="pago-fecha" mensaje={e.fecha} />
        </div>
        <div className="field">
          <label className="lbl" htmlFor="pago-recibido-por">¿Quién recibió el pago? <span className="req">*</span></label>
          <select
            id="pago-recibido-por"
            className="sel"
            value={recibidoPor}
            onChange={(ev) => setRecibidoPor(ev.target.value as EntradaPago['recibido_por'])}
            data-testid="pago-recibido-por"
          >
            {RECIBIDO_POR.map((r) => <option key={r.valor} value={r.valor}>{r.texto}</option>)}
          </select>
          <ErrorCampo id="pago-recibido-por" mensaje={e.recibido_por} />
        </div>
        <div className="field">
          <label className="lbl" htmlFor="pago-medio">Medio de pago <span className="req">*</span></label>
          <select id="pago-medio" className="sel" value={medio} onChange={(ev) => setMedio(ev.target.value)} data-testid="pago-medio">
            {MEDIOS_PAGO.map((m) => <option key={m.valor} value={m.valor}>{m.texto}</option>)}
          </select>
          <ErrorCampo id="pago-medio" mensaje={e.medio} />
        </div>
        <div className="field full">
          <label className="lbl" htmlFor="pago-cuota">Aplicar a</label>
          <select
            id="pago-cuota"
            className="sel"
            value={cuotaId ?? ''}
            onChange={(ev) => setCuotaId(ev.target.value ? Number(ev.target.value) : null)}
            data-testid="pago-cuota"
          >
            <option value="">Las cuotas más antiguas primero</option>
            {conSaldo.map((c) => (
              <option key={c.id} value={c.id}>
                Cuota {c.etiqueta} · vence {fechaIso(c.fecha_vencimiento)} · saldo {pesos(c.saldo)}
              </option>
            ))}
          </select>
          <ErrorCampo id="pago-cuota" mensaje={e.cuota_id} />
        </div>
        <div className="field full">
          <label className="lbl" htmlFor="pago-referencia">Referencia</label>
          <input id="pago-referencia" className="inp" maxLength={120} value={referencia} onChange={(ev) => setReferencia(ev.target.value)} data-testid="pago-referencia" />
        </div>
      </div>
      <PieModal onCancelar={onCerrar} onGuardar={guardar} guardando={guardando} texto="Registrar pago" testId="btn-guardar-pago" />
    </Modal>
  );
}
