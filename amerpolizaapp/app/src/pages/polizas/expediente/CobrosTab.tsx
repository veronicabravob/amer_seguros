/** HU-029 + HU-033 — pestaña "Cartera y cobro" del detalle de la póliza. */

import { useState } from 'react';
import { Link } from 'react-router-dom';
import { haceCuanto } from '../../../api/clientes';
import {
  cambiarPeriodicidad,
  CANALES_COBRO,
  claseDeEstadoCobro,
  claseDeEstadoCuota,
  entradasDeBitacora,
  erroresDe,
  fechaIso,
  hoyIso,
  MEDIOS_PAGO,
  montoDeEntrada,
  obtenerBitacoraCobro,
  PERIODICIDADES,
  RECIBIDO_POR,
  registrarGestion,
  registrarPago,
  RESULTADOS_COBRO,
  SIN_ERRORES,
  textoDeEstadoCuota,
  type BitacoraCobro,
  type CuotaCartera,
  type EntradaGestion,
  type EntradaPago,
  type ErroresFormulario,
  type PagoCobro,
  type Periodicidad,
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
  if (b === null) return <div className="card empty">Cargando cartera y cobro…</div>;

  const entradas = entradasDeBitacora(b);
  const listo = () => {
    setModal(null);
    consulta.recargar();
  };

  return (
    <div data-testid="cobros">
      <Cartera polizaId={polizaId} bitacora={b} onCambio={consulta.recargar} />

      <div className="det-grid">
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
                    {e.recibo && (
                      <div style={{ fontSize: 12.5, marginTop: 2 }}>
                        Recibo{' '}
                        <Link to={`/cobros/recibos/${e.recibo.id}`} className="mono" data-testid="cobro-recibo">
                          {e.recibo.numero}
                        </Link>
                      </div>
                    )}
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
          <div className="kv" data-testid="cobro-cuotas-vencidas">
            <span className="k">Cuotas vencidas</span>
            <span className="v">
              {b.cuotas_vencidas === 0 ? 'Ninguna' : `${b.cuotas_vencidas} · ${pesos(b.saldo_vencido)}`}
            </span>
          </div>
          <div className="kv">
            <span className="k" style={{ fontWeight: 700, color: 'var(--ink)' }}>Saldo pendiente</span>
            <span className="v money" style={{ color: 'var(--ink)' }} data-testid="cobro-saldo">{pesos(b.saldo)}</span>
          </div>
        </div>
      </div>

      {modal === 'gestion' && <ModalGestion polizaId={polizaId} onCerrar={() => setModal(null)} onListo={listo} />}
      {modal === 'pago' && (
        <ModalPago
          polizaId={polizaId}
          saldo={b.saldo}
          cuotas={b.cuotas}
          onCerrar={() => setModal(null)}
          onListo={listo}
          onRegistrado={consulta.recargar}
        />
      )}
    </div>
  );
}

/** HU-033 — plan de cuotas: periodicidad, tabla de cuotas y totales. */
function Cartera({ polizaId, bitacora: b, onCambio }: { polizaId: number; bitacora: BitacoraCobro; onCambio: () => void }) {
  const [periodicidad, setPeriodicidad] = useState<Periodicidad | ''>(b.periodicidad_valor ?? '');
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const cambio = periodicidad !== '' && periodicidad !== b.periodicidad_valor;
  const suma = (campo: 'valor' | 'pagado' | 'saldo') => b.cuotas.reduce((t, c) => t + Number(c[campo]), 0);

  async function aplicar() {
    if (periodicidad === '') return;
    setGuardando(true);
    setError(null);
    try {
      await cambiarPeriodicidad(polizaId, periodicidad);
      onCambio();
    } catch (fallo) {
      const e = erroresDe(fallo);
      setError(e.general ?? Object.values(e.campos)[0] ?? 'No se pudo cambiar la periodicidad');
    } finally {
      setGuardando(false);
    }
  }

  return (
    <div className="card" style={{ marginBottom: 16 }} data-testid="cartera">
      <EncabezadoPestana titulo="Cartera · plan de cuotas">
        {b.puede_cambiar_periodicidad ? (
          <>
            <label className="hint" htmlFor="cartera-periodicidad">Periodicidad</label>
            <select
              id="cartera-periodicidad"
              className="sel"
              value={periodicidad}
              onChange={(e) => setPeriodicidad(e.target.value as Periodicidad)}
              data-testid="cartera-periodicidad"
            >
              {PERIODICIDADES.map((p) => <option key={p.valor} value={p.valor}>{p.texto}</option>)}
            </select>
            {cambio && (
              <button className="btn btn-sm" type="button" onClick={aplicar} disabled={guardando} data-testid="btn-cambiar-periodicidad">
                {guardando ? 'Cambiando…' : 'Cambiar'}
              </button>
            )}
          </>
        ) : (
          <span className="hint" data-testid="cartera-periodicidad-texto">Periodicidad: {b.periodicidad ?? '—'}</span>
        )}
      </EncabezadoPestana>
      {error !== null && (
        <div style={{ padding: '0 20px' }}>
          <AvisoError mensaje={error} testid="cartera-error" />
        </div>
      )}
      {cambio && (
        <p className="hint" style={{ padding: '0 20px' }}>Se rehacen sólo las cuotas sin abonos; lo pagado no cambia.</p>
      )}
      {b.cuotas.length === 0 ? (
        <div className="empty" data-testid="cartera-vacia">Sin valor por cobrar</div>
      ) : (
        <div className="tblwrap">
          <table className="tbl tbl-pol">
            <thead>
              <tr>
                <th>Cuota</th>
                <th>Vencimiento</th>
                <th>Valor</th>
                <th>Pagado</th>
                <th>Saldo</th>
                <th>Estado de la cuota</th>
              </tr>
            </thead>
            <tbody>
              {b.cuotas.map((c) => (
                <tr key={c.id} data-testid="cuota-fila">
                  <td className="mono" data-testid="cuota-numero">{c.etiqueta}</td>
                  <td>{fechaIso(c.fecha_vencimiento)}</td>
                  <td className="money">{pesos(c.valor)}</td>
                  <td className="money" data-testid="cuota-pagado">{pesos(c.pagado)}</td>
                  <td className="money" data-testid="cuota-saldo">{pesos(c.saldo)}</td>
                  <td data-testid="cuota-estado">
                    <StatusBadge label={textoDeEstadoCuota(c)} cls={claseDeEstadoCuota(c.estado)} />
                  </td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr data-testid="cartera-totales">
                <td style={{ fontWeight: 700 }}>Total</td>
                <td />
                <td className="money" style={{ fontWeight: 700 }}>{pesos(suma('valor'))}</td>
                <td className="money" style={{ fontWeight: 700 }}>{pesos(suma('pagado'))}</td>
                <td className="money" style={{ fontWeight: 700 }}>{pesos(suma('saldo'))}</td>
                <td />
              </tr>
            </tfoot>
          </table>
        </div>
      )}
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

type PropsPago = {
  polizaId: number;
  saldo: string;
  cuotas: CuotaCartera[];
  onCerrar: () => void;
  onListo: () => void;
  /** HU-034: el pago quedó registrado con recibo; la cartera se recarga y el modal lo ofrece. */
  onRegistrado: () => void;
};

function ModalPago({ polizaId, saldo, cuotas, onCerrar, onListo, onRegistrado }: PropsPago) {
  const [valor, setValor] = useState('');
  const [fecha, setFecha] = useState(hoyIso());
  const [referencia, setReferencia] = useState('');
  // HU-033 D6: preselección del caso común (AMER, transferencia, cuotas más antiguas).
  const [recibidoPor, setRecibidoPor] = useState<EntradaPago['recibido_por']>('amer');
  const [medio, setMedio] = useState('transferencia');
  const [cuotaId, setCuotaId] = useState<number | null>(null);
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
