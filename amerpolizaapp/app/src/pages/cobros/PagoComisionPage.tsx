/**
 * HU-036 — comprobante imprimible de un pago de comisiones (`/cobros/pagos-comision/:id`).
 *
 * «Imprimir» usa la impresión del navegador (también «Guardar como PDF»); la hoja `@media print`
 * de HU-034 oculta el marco y lo marcado `.no-print`. Con `comisiones.anular` (y el pago
 * registrado) se anula con un motivo (D6); el anulado se imprime con la marca «ANULADO».
 */

import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { anularPagoComision, obtenerPagoComision } from '../../api/comisionesPorCobrar';
import { erroresDe, fechaIso, SIN_ERRORES, type ErroresFormulario } from '../../api/expediente';
import { claseDeGiro } from '../../api/giros';
import { fechaDeDia } from '../../api/polizas';
import { pesosConSigno } from '../../api/recibos';
import { useConsulta } from '../../api/useConsulta';
import Modal from '../../components/ui/Modal';
import StatusBadge from '../../components/ui/StatusBadge';
import { useSesion } from '../../context/useSesion';
import { pesos } from '../../data/helpers';
import { AvisoError, ErrorCampo, PieModal } from '../polizas/expediente/comun';

export default function PagoComisionPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { usuario } = useSesion();
  const pagoId = Number(id);
  const valido = Number.isInteger(pagoId) && pagoId > 0;
  const { datos: p, error, recargar } = useConsulta((signal) => obtenerPagoComision(pagoId, signal), [pagoId], { activa: valido });
  const [anulando, setAnulando] = useState(false);

  if (!valido || error?.estado === 404) {
    return (
      <div className="card empty" data-testid="pago-comision-no-encontrado">
        Pago de comisiones no encontrado
        <div style={{ marginTop: 12 }}>
          <Link to="/cobros/comisiones" className="btn btn-sm">Volver a Comisiones por cobrar</Link>
        </div>
      </div>
    );
  }
  if (error !== null) return <div className="card empty">{error.message}</div>;
  if (p === null) return <div className="card empty">Cargando pago…</div>;

  const a = p.aseguradora_detalle;
  return (
    <>
      <div className="det-back no-print" onClick={() => navigate(`/cobros/comisiones/${p.aseguradora_id}`)} role="link" data-testid="btn-volver-pago-comision">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        Volver a {p.aseguradora}
      </div>

      <div className="pagehd no-print">
        <div>
          <h1 className="h1">Comprobante de pago de comisiones</h1>
          <p className="psub">Comisiones que {p.aseguradora} le pagó a la agencia</p>
        </div>
        <div style={{ display: 'flex', gap: 10 }}>
          {p.puede_anular && (
            <button className="btn" type="button" onClick={() => setAnulando(true)} data-testid="btn-anular-pago-comision">
              Anular pago
            </button>
          )}
          <button className="btn btn-pri" type="button" onClick={() => window.print()} data-testid="btn-imprimir-pago-comision">
            Imprimir
          </button>
        </div>
      </div>

      <div className="card" data-testid="pago-comision">
        <div className="rc-hd">
          <div>
            <div style={{ fontWeight: 800 }}>{usuario?.agencia ?? 'AMER Seguros'}</div>
            <div className="hint" style={{ fontSize: 12 }}>Comisiones recibidas de la aseguradora</div>
          </div>
          <div style={{ textAlign: 'right' }}>
            <div className="hint">Pago de comisiones</div>
            <div className="rc-num mono" data-testid="pago-comision-numero">{p.numero}</div>
            <div style={{ marginTop: 4 }} data-testid="pago-comision-estado">
              <StatusBadge label={p.estado_texto} cls={claseDeGiro(p.estado)} />
            </div>
          </div>
        </div>

        {p.estado === 'anulado' && (
          <div className="rc-anulado" data-testid="pago-comision-anulado">
            ANULADO{p.anulado_en ? ` el ${fechaIso(p.anulado_en)}` : ''}{p.anulado_por ? ` por ${p.anulado_por}` : ''} · Motivo: {p.motivo_anulacion}
          </div>
        )}

        <div className="fgrid" style={{ padding: '16px 22px' }}>
          <div>
            <div className="hint">Aseguradora</div>
            <div style={{ fontWeight: 700 }} data-testid="pago-comision-aseguradora">{a.nombre}</div>
            <div className="mono hint" style={{ fontSize: 12 }}>NIT {a.nit}</div>
          </div>
          <div style={{ textAlign: 'right' }}>
            <div className="hint">Fecha</div>
            <div style={{ fontWeight: 700 }}>{fechaDeDia(p.fecha)}</div>
            <div className="hint">
              Medio: <b>{p.medio_texto}</b> · Ref. <b className="mono" data-testid="pago-comision-referencia">{p.referencia}</b>
            </div>
          </div>
        </div>

        <div className="tblwrap">
          <table className="tbl tbl-pol">
            <thead>
              <tr>
                <th>Póliza</th>
                <th>Cliente</th>
                <th>Cuota</th>
                <th>Comisión cobrada</th>
              </tr>
            </thead>
            <tbody>
              {p.cuotas.map((c) => (
                <tr key={c.cuota_id} data-testid="pago-comision-cuota">
                  <td className="mono">{c.poliza_numero}</td>
                  <td>
                    {c.cliente}
                    <div className="cli-doc mono">{c.documento}</div>
                  </td>
                  <td>{c.etiqueta}</td>
                  <td className="money" data-testid="pago-comision-cuota-valor">
                    {pesosConSigno(c.valor)}
                    {Number(c.valor) < 0 && <div className="cli-doc">Cobrado de más descontado</div>}
                  </td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              {Number(p.retenciones) !== 0 && (
                <tr>
                  <td colSpan={3} style={{ fontWeight: 700 }}>Retenciones informadas por la aseguradora</td>
                  <td className="money" data-testid="pago-comision-retenciones">{pesos(p.retenciones)}</td>
                </tr>
              )}
              <tr>
                <td colSpan={3} style={{ fontWeight: 700 }}>
                  Valor recibido{Number(p.cobrado_de_mas) !== 0 && ` (descuenta ${pesosConSigno(p.cobrado_de_mas)} cobrados de más)`}
                </td>
                <td className="money rc-total" data-testid="pago-comision-total">{pesos(p.valor)}</td>
              </tr>
            </tfoot>
          </table>
        </div>

        {p.observacion && <p className="hint" style={{ padding: '14px 22px 0', fontSize: 12.5 }} data-testid="pago-comision-observacion">{p.observacion}</p>}
        <div className="rc-firma">
          <div>Registró: {p.registrado_por ?? '—'} · {fechaIso(p.registrado_en)}</div>
          <div>Recibido por la agencia</div>
        </div>
      </div>

      {anulando && (
        <ModalAnularPago
          id={p.id}
          numero={p.numero}
          onCerrar={() => setAnulando(false)}
          onListo={() => {
            setAnulando(false);
            recargar();
          }}
        />
      )}
    </>
  );
}

function ModalAnularPago({ id, numero, onCerrar, onListo }: { id: number; numero: string; onCerrar: () => void; onListo: () => void }) {
  const [motivo, setMotivo] = useState('');
  const [errores, setErrores] = useState<ErroresFormulario>(SIN_ERRORES);
  const [guardando, setGuardando] = useState(false);

  async function guardar() {
    setGuardando(true);
    setErrores(SIN_ERRORES);
    try {
      await anularPagoComision(id, motivo);
      onListo();
    } catch (fallo) {
      setErrores(erroresDe(fallo));
      setGuardando(false);
    }
  }

  return (
    <Modal title={`Anular el pago ${numero}`} onClose={onCerrar}>
      {errores.general !== null && <AvisoError mensaje={errores.general} testid="anular-pago-comision-error" />}
      <p className="hint" style={{ marginBottom: 10, fontSize: 12.5 }}>
        Lo cobrado vuelve a quedar por cobrar en las cuotas de la aseguradora. El pago no se borra: queda anulado con su motivo.
      </p>
      <div className="field">
        <label className="lbl" htmlFor="anular-pago-comision-motivo">Motivo <span className="req">*</span></label>
        <textarea
          id="anular-pago-comision-motivo"
          className="inp"
          rows={3}
          maxLength={300}
          value={motivo}
          onChange={(ev) => setMotivo(ev.target.value)}
          aria-invalid={errores.campos.motivo !== undefined}
          aria-describedby={errores.campos.motivo !== undefined ? 'anular-pago-comision-motivo-error' : undefined}
          data-testid="anular-pago-comision-motivo"
        />
        <ErrorCampo id="anular-pago-comision-motivo" mensaje={errores.campos.motivo} />
      </div>
      <PieModal onCancelar={onCerrar} onGuardar={guardar} guardando={guardando} texto="Anular pago" testId="btn-confirmar-anular-pago-comision" />
    </Modal>
  );
}
