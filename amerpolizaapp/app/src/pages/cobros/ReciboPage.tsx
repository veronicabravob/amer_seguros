/**
 * HU-034 — recibo de caja imprimible (`/cobros/recibos/:id`).
 *
 * «Imprimir» usa la impresión del navegador (también «Guardar como PDF»): la hoja `@media print`
 * oculta el marco de la aplicación y todo lo marcado `.no-print`. Con `caja.anular` (y el recibo
 * emitido) se anula con un motivo; el anulado se imprime con la marca «ANULADO».
 */

import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { erroresDe, fechaIso, SIN_ERRORES, type ErroresFormulario } from '../../api/expediente';
import { fechaDeDia } from '../../api/polizas';
import { anularRecibo, claseDeRecibo, obtenerRecibo } from '../../api/recibos';
import { useConsulta } from '../../api/useConsulta';
import Modal from '../../components/ui/Modal';
import StatusBadge from '../../components/ui/StatusBadge';
import { useSesion } from '../../context/useSesion';
import { pesos } from '../../data/helpers';
import { AvisoError, ErrorCampo, PieModal } from '../polizas/expediente/comun';

export default function ReciboPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { usuario } = useSesion();
  const reciboId = Number(id);
  const valido = Number.isInteger(reciboId) && reciboId > 0;
  const { datos: r, error, recargar } = useConsulta((signal) => obtenerRecibo(reciboId, signal), [reciboId], {
    activa: valido,
  });
  const [anulando, setAnulando] = useState(false);

  if (!valido || error?.estado === 404) {
    return (
      <div className="card empty" data-testid="recibo-no-encontrado">
        Recibo no encontrado
        <div style={{ marginTop: 12 }}>
          <Link to="/cobros/recibos" className="btn btn-sm">Volver a Recibos y caja</Link>
        </div>
      </div>
    );
  }
  if (error !== null) return <div className="card empty">{error.message}</div>;
  if (r === null) return <div className="card empty">Cargando recibo…</div>;

  return (
    <>
      <div className="det-back no-print" onClick={() => navigate('/cobros/recibos')} role="link" data-testid="btn-volver-recibos">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        Volver a Recibos y caja
      </div>

      <div className="pagehd no-print">
        <div>
          <h1 className="h1">Recibo de caja</h1>
          <p className="psub">Pago recibido por AMER · {r.sede}</p>
        </div>
        <div style={{ display: 'flex', gap: 10 }}>
          {r.puede_anular && (
            <button className="btn" type="button" onClick={() => setAnulando(true)} data-testid="btn-anular-recibo">
              Anular recibo
            </button>
          )}
          <button className="btn btn-pri" type="button" onClick={() => window.print()} data-testid="btn-imprimir-recibo">
            Imprimir
          </button>
        </div>
      </div>

      <div className="card" data-testid="recibo">
        <div className="rc-hd">
          <div>
            <div style={{ fontWeight: 800 }}>{usuario?.agencia ?? 'AMER Seguros'}</div>
            <div className="hint" style={{ fontSize: 12 }}>
              Sede {r.sede_detalle.nombre} · {r.sede_detalle.direccion}, {r.sede_detalle.ciudad}
            </div>
            <div className="hint" style={{ fontSize: 12 }}>{r.sede_detalle.telefono} · {r.sede_detalle.correo}</div>
          </div>
          <div style={{ textAlign: 'right' }}>
            <div className="hint">Recibo de caja</div>
            <div className="rc-num mono" data-testid="recibo-numero">{r.numero}</div>
            <div style={{ marginTop: 4 }} data-testid="recibo-estado">
              <StatusBadge label={r.estado_texto} cls={claseDeRecibo(r.estado)} />
            </div>
          </div>
        </div>

        {r.estado === 'anulado' && (
          <div className="rc-anulado" data-testid="recibo-anulado">
            ANULADO{r.anulado_en ? ` el ${fechaIso(r.anulado_en)}` : ''}{r.anulado_por ? ` por ${r.anulado_por}` : ''} · Motivo: {r.motivo_anulacion}
          </div>
        )}

        <div className="fgrid" style={{ padding: '16px 22px' }}>
          <div>
            <div className="hint">Recibimos de</div>
            <div style={{ fontWeight: 700 }} data-testid="recibo-cliente">{r.cliente}</div>
            <div className="mono hint" style={{ fontSize: 12 }}>{r.tipo_documento} {r.documento}</div>
          </div>
          <div style={{ textAlign: 'right' }}>
            <div className="hint">Fecha</div>
            <div style={{ fontWeight: 700 }}>{fechaDeDia(r.fecha)}</div>
            <div className="hint">Medio: <b data-testid="recibo-medio">{r.medio_texto}</b>{r.referencia ? ` · Ref. ${r.referencia}` : ''}</div>
          </div>
        </div>

        <div className="tblwrap">
          <table className="tbl tbl-pol">
            <thead>
              <tr>
                <th>Póliza</th>
                <th>Aseguradora</th>
                <th>Cuotas abonadas</th>
                <th>Valor</th>
              </tr>
            </thead>
            <tbody>
              {r.pagos.map((p) => (
                <tr key={p.id} data-testid="recibo-pago">
                  <td>
                    <Link to={`/polizas/${p.poliza_id}?tab=cobros`} className="pnum mono">{p.poliza_numero}</Link>
                    <div className="cli-doc">{p.ramo}</div>
                  </td>
                  <td>{p.aseguradora}</td>
                  <td data-testid="recibo-cuotas">
                    {p.cuotas.map((c) => `Cuota ${c.etiqueta} (${pesos(c.valor)})`).join(' · ')}
                  </td>
                  <td className="money">{pesos(p.valor)}</td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr>
                <td colSpan={3} style={{ fontWeight: 700 }}>Total recibido</td>
                <td className="money rc-total" data-testid="recibo-total">{pesos(r.valor)}</td>
              </tr>
            </tfoot>
          </table>
        </div>

        <div className="rc-firma">
          <div>Recibió: {r.emitido_por ?? '—'}</div>
          <div>Firma del cliente</div>
        </div>
        <p className="hint no-print" style={{ padding: '0 22px 16px' }} data-testid="recibo-cuadre">
          {r.cuadre_id === null ? 'Por cuadrar en la caja de la sede' : `Cuadrado en la caja del ${fechaDeDia(r.cuadre_fecha ?? '')}`}
        </p>
      </div>

      {anulando && (
        <ModalAnular
          id={r.id}
          numero={r.numero}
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

function ModalAnular({ id, numero, onCerrar, onListo }: { id: number; numero: string; onCerrar: () => void; onListo: () => void }) {
  const [motivo, setMotivo] = useState('');
  const [errores, setErrores] = useState<ErroresFormulario>(SIN_ERRORES);
  const [guardando, setGuardando] = useState(false);

  async function guardar() {
    setGuardando(true);
    setErrores(SIN_ERRORES);
    try {
      await anularRecibo(id, motivo);
      onListo();
    } catch (fallo) {
      setErrores(erroresDe(fallo));
      setGuardando(false);
    }
  }

  return (
    <Modal title={`Anular el recibo ${numero}`} onClose={onCerrar}>
      {errores.general !== null && <AvisoError mensaje={errores.general} testid="anular-error" />}
      <p className="hint" style={{ marginBottom: 10, fontSize: 12.5 }}>
        Los pagos del recibo se revierten en las cuotas (vuelven a tener saldo). Si la caja ya se cerró, la anulación se
        descuenta en el cuadre siguiente.
      </p>
      <div className="field">
        <label className="lbl" htmlFor="anular-motivo">Motivo <span className="req">*</span></label>
        <textarea
          id="anular-motivo"
          className="inp"
          rows={3}
          maxLength={300}
          value={motivo}
          onChange={(ev) => setMotivo(ev.target.value)}
          aria-invalid={errores.campos.motivo !== undefined}
          aria-describedby={errores.campos.motivo !== undefined ? 'anular-motivo-error' : undefined}
          data-testid="anular-motivo"
        />
        <ErrorCampo id="anular-motivo" mensaje={errores.campos.motivo} />
      </div>
      <PieModal onCancelar={onCerrar} onGuardar={guardar} guardando={guardando} texto="Anular recibo" testId="btn-confirmar-anulacion" />
    </Modal>
  );
}
