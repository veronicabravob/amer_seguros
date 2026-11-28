/** HU-029 — pestaña "Bitácora de cobro" del detalle de la póliza. */

import { useState } from 'react';
import { haceCuanto } from '../../../api/clientes';
import {
  CANALES_COBRO,
  claseDeEstadoCobro,
  entradasDeBitacora,
  erroresDe,
  fechaIso,
  hoyIso,
  montoDeEntrada,
  obtenerBitacoraCobro,
  registrarGestion,
  registrarPago,
  RESULTADOS_COBRO,
  SIN_ERRORES,
  type EntradaGestion,
  type ErroresFormulario,
} from '../../../api/expediente';
import { useConsulta } from '../../../api/useConsulta';
import Modal from '../../../components/ui/Modal';
import StatusBadge from '../../../components/ui/StatusBadge';
import { pesos } from '../../../data/helpers';
import { AvisoError, EncabezadoPestana, ErrorCampo, PieModal } from './comun';

type Props = { polizaId: number };

export default function CobrosTab({ polizaId }: Props) {
  const consulta = useConsulta((signal) => obtenerBitacoraCobro(polizaId, signal), [polizaId]);
  const [modal, setModal] = useState<'gestion' | 'pago' | null>(null);
  const b = consulta.datos;

  if (consulta.error !== null) return <div className="card empty">{consulta.error.message}</div>;
  if (b === null) return <div className="card empty">Cargando bitácora de cobro…</div>;

  const entradas = entradasDeBitacora(b);
  const listo = () => {
    setModal(null);
    consulta.recargar();
  };

  return (
    <div className="det-grid" data-testid="cobros">
      <div className="card">
        <EncabezadoPestana titulo="Bitácora de cobro">
          {b.puede_registrar ? (
            <>
              <button className="btn btn-sm" type="button" onClick={() => setModal('pago')} disabled={Number(b.saldo) <= 0} data-testid="btn-registrar-pago">
                Registrar pago
              </button>
              <button className="btn btn-pri btn-sm" type="button" onClick={() => setModal('gestion')} data-testid="btn-registrar-gestion">
                Registrar gestión
              </button>
            </>
          ) : (
            <span className="hint" data-testid="cobros-solo-lectura">Sólo lectura</span>
          )}
        </EncabezadoPestana>
        <div className="timeline" style={{ padding: '10px 20px 18px' }}>
          {entradas.length === 0 ? (
            <div className="empty" data-testid="cobros-vacio">Aún no hay gestiones de cobro</div>
          ) : (
            entradas.map((e) => (
              <div className="tl-item" key={e.clave} data-testid="cobro-entrada">
                <div className="tl-dot" />
                <div style={{ minWidth: 0 }}>
                  <div className="tl-t">
                    {e.titulo}
                    {e.etiqueta && (
                      <span className="badge st-off" style={{ marginLeft: 8 }} data-testid="cobro-resultado">
                        {e.etiqueta}
                      </span>
                    )}
                  </div>
                  {e.detalle && <div style={{ fontSize: 12.5, marginTop: 2 }}>{e.detalle}</div>}
                  <div className="tl-d">
                    {haceCuanto(e.fecha)}
                    {e.autor ? ` · ${e.autor}` : ''}
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      <div className="card side-card" data-testid="cobro-estado-card">
        <div className="sc-hd">Estado de cobro</div>
        <div className="kv">
          <span className="k">Estado</span>
          <span className="v" data-testid="cobro-estado">
            <StatusBadge label={b.estado} cls={claseDeEstadoCobro(b.estado)} />
          </span>
        </div>
        {b.fecha_compromiso !== null && (
          <div className="kv" data-testid="cobro-fecha-compromiso">
            <span className="k">Fecha comprometida</span>
            <span className="v">{fechaIso(b.fecha_compromiso)}</span>
          </div>
        )}
        <div className="kv" data-testid="cobro-proximo">
          <span className="k">Próximo contacto</span>
          <span className="v">
            {b.proximo_contacto === null ? '—' : fechaIso(b.proximo_contacto)}
            {b.pendiente && <span className="badge st-vencer" style={{ marginLeft: 6 }} data-testid="cobro-pendiente">Pendiente hoy</span>}
          </span>
        </div>
        <div className="kv">
          <span className="k">Total a pagar</span>
          <span className="v money">{pesos(b.total_pagar)}</span>
        </div>
        <div className="kv">
          <span className="k">Pagado</span>
          <span className="v money" data-testid="cobro-pagado">{pesos(b.pagado)}</span>
        </div>
        <div className="kv">
          <span className="k" style={{ fontWeight: 700, color: 'var(--ink)' }}>Saldo pendiente</span>
          <span className="v money" style={{ color: 'var(--ink)' }} data-testid="cobro-saldo">{pesos(b.saldo)}</span>
        </div>
      </div>

      {modal === 'gestion' && <ModalGestion polizaId={polizaId} onCerrar={() => setModal(null)} onListo={listo} />}
      {modal === 'pago' && <ModalPago polizaId={polizaId} saldo={b.saldo} onCerrar={() => setModal(null)} onListo={listo} />}
    </div>
  );
}

function ModalGestion({ polizaId, onCerrar, onListo }: { polizaId: number; onCerrar: () => void; onListo: () => void }) {
  const [entrada, setEntrada] = useState<EntradaGestion>({
    canal: 'llamada',
    resultado: 'no_contesta',
    observacion: '',
    fecha_compromiso: null,
    proximo_contacto: null,
  });
  const [errores, setErrores] = useState<ErroresFormulario>(SIN_ERRORES);
  const [guardando, setGuardando] = useState(false);
  const cambiar = (parcial: Partial<EntradaGestion>) => setEntrada((e) => ({ ...e, ...parcial }));
  const compromiso = entrada.resultado === 'pago_comprometido';

  async function guardar() {
    setGuardando(true);
    setErrores(SIN_ERRORES);
    try {
      await registrarGestion(polizaId, { ...entrada, fecha_compromiso: compromiso ? entrada.fecha_compromiso : null });
      onListo();
    } catch (fallo) {
      setErrores(erroresDe(fallo));
    } finally {
      setGuardando(false);
    }
  }

  const e = errores.campos;
  return (
    <Modal title="Registrar gestión de cobro" onClose={onCerrar}>
      {errores.general !== null && <AvisoError mensaje={errores.general} testid="gestion-error" />}
      <div className="fgrid">
        <div className="field">
          <label className="lbl" htmlFor="gestion-canal">Canal <span className="req">*</span></label>
          <select id="gestion-canal" className="sel" value={entrada.canal} onChange={(ev) => cambiar({ canal: ev.target.value })} data-testid="gestion-canal">
            {CANALES_COBRO.map((c) => <option key={c.valor} value={c.valor}>{c.texto}</option>)}
          </select>
        </div>
        <div className="field">
          <label className="lbl" htmlFor="gestion-resultado">Resultado <span className="req">*</span></label>
          <select id="gestion-resultado" className="sel" value={entrada.resultado} onChange={(ev) => cambiar({ resultado: ev.target.value })} data-testid="gestion-resultado">
            {RESULTADOS_COBRO.map((r) => <option key={r.valor} value={r.valor}>{r.texto}</option>)}
          </select>
        </div>
        <div className="field full">
          <label className="lbl" htmlFor="gestion-observacion">Observación <span className="req">*</span></label>
          <textarea
            id="gestion-observacion"
            className="inp"
            rows={3}
            maxLength={500}
            value={entrada.observacion}
            onChange={(ev) => cambiar({ observacion: ev.target.value })}
            aria-invalid={e.observacion !== undefined}
            aria-describedby={e.observacion !== undefined ? 'gestion-observacion-error' : undefined}
            data-testid="gestion-observacion"
          />
          <ErrorCampo id="gestion-observacion" mensaje={e.observacion} />
        </div>
        {compromiso && (
          <div className="field">
            <label className="lbl" htmlFor="gestion-compromiso">Fecha comprometida <span className="req">*</span></label>
            <input
              id="gestion-compromiso"
              className="inp"
              type="date"
              min={hoyIso()}
              value={entrada.fecha_compromiso ?? ''}
              onChange={(ev) => cambiar({ fecha_compromiso: ev.target.value || null })}
              aria-invalid={e.fecha_compromiso !== undefined}
              aria-describedby={e.fecha_compromiso !== undefined ? 'gestion-compromiso-error' : undefined}
              data-testid="gestion-compromiso"
            />
            <ErrorCampo id="gestion-compromiso" mensaje={e.fecha_compromiso} />
          </div>
        )}
        <div className="field">
          <label className="lbl" htmlFor="gestion-proximo">Próximo contacto</label>
          <input
            id="gestion-proximo"
            className="inp"
            type="date"
            min={hoyIso()}
            value={entrada.proximo_contacto ?? ''}
            onChange={(ev) => cambiar({ proximo_contacto: ev.target.value || null })}
            aria-invalid={e.proximo_contacto !== undefined}
            aria-describedby={e.proximo_contacto !== undefined ? 'gestion-proximo-error' : undefined}
            data-testid="gestion-proximo"
          />
          <ErrorCampo id="gestion-proximo" mensaje={e.proximo_contacto} />
        </div>
      </div>
      <PieModal onCancelar={onCerrar} onGuardar={guardar} guardando={guardando} texto="Registrar gestión" testId="btn-guardar-gestion" />
    </Modal>
  );
}

function ModalPago({ polizaId, saldo, onCerrar, onListo }: { polizaId: number; saldo: string; onCerrar: () => void; onListo: () => void }) {
  const [valor, setValor] = useState('');
  const [fecha, setFecha] = useState(hoyIso());
  const [referencia, setReferencia] = useState('');
  const [errores, setErrores] = useState<ErroresFormulario>(SIN_ERRORES);
  const [guardando, setGuardando] = useState(false);

  async function guardar() {
    setGuardando(true);
    setErrores(SIN_ERRORES);
    try {
      await registrarPago(polizaId, { valor: montoDeEntrada(valor), fecha, referencia });
      onListo();
    } catch (fallo) {
      setErrores(erroresDe(fallo));
    } finally {
      setGuardando(false);
    }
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
        <div className="field full">
          <label className="lbl" htmlFor="pago-referencia">Referencia</label>
          <input id="pago-referencia" className="inp" maxLength={120} value={referencia} onChange={(ev) => setReferencia(ev.target.value)} data-testid="pago-referencia" />
        </div>
      </div>
      <PieModal onCancelar={onCerrar} onGuardar={guardar} guardando={guardando} texto="Registrar pago" testId="btn-guardar-pago" />
    </Modal>
  );
}
