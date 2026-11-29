/**
 * HU-035 — comprobante imprimible de un giro a una aseguradora (`/cobros/giros/:id`).
 *
 * «Imprimir» usa la impresión del navegador (también «Guardar como PDF»); la hoja `@media print`
 * de HU-034 oculta el marco y lo marcado `.no-print`. Con `giros.anular` (y el giro registrado) se
 * anula con un motivo (D6); el anulado se imprime con la marca «ANULADO».
 */

import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { erroresDe, fechaIso, SIN_ERRORES, type ErroresFormulario } from '../../api/expediente';
import { anularGiro, claseDeGiro, obtenerGiro } from '../../api/giros';
import { fechaDeDia } from '../../api/polizas';
import { pesosConSigno } from '../../api/recibos';
import { useConsulta } from '../../api/useConsulta';
import Modal from '../../components/ui/Modal';
import StatusBadge from '../../components/ui/StatusBadge';
import { useSesion } from '../../context/useSesion';
import { pesos } from '../../data/helpers';
import { AvisoError, ErrorCampo, PieModal } from '../polizas/expediente/comun';

export default function GiroPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { usuario } = useSesion();
  const giroId = Number(id);
  const valido = Number.isInteger(giroId) && giroId > 0;
  const { datos: g, error, recargar } = useConsulta((signal) => obtenerGiro(giroId, signal), [giroId], { activa: valido });
  const [anulando, setAnulando] = useState(false);

  if (!valido || error?.estado === 404) {
    return (
      <div className="card empty" data-testid="giro-no-encontrado">
        Giro no encontrado
        <div style={{ marginTop: 12 }}>
          <Link to="/cobros/por-pagar" className="btn btn-sm">Volver a Por pagar a aseguradoras</Link>
        </div>
      </div>
    );
  }
  if (error !== null) return <div className="card empty">{error.message}</div>;
  if (g === null) return <div className="card empty">Cargando giro…</div>;

  const a = g.aseguradora_detalle;
  // HU-020 RN-2: sin `comisiones.ver` el API no manda la comisión y sus filas no se muestran.
  const conComision = g.gira_neto && g.total_comision !== null;
  return (
    <>
      <div className="det-back no-print" onClick={() => navigate(`/cobros/por-pagar/${g.aseguradora_id}`)} role="link" data-testid="btn-volver-giro">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        Volver a {g.aseguradora}
      </div>

      <div className="pagehd no-print">
        <div>
          <h1 className="h1">Comprobante de giro</h1>
          <p className="psub">Primas recibidas por AMER giradas a {g.aseguradora}</p>
        </div>
        <div style={{ display: 'flex', gap: 10 }}>
          {g.puede_anular && (
            <button className="btn" type="button" onClick={() => setAnulando(true)} data-testid="btn-anular-giro">
              Anular giro
            </button>
          )}
          <button className="btn btn-pri" type="button" onClick={() => window.print()} data-testid="btn-imprimir-giro">
            Imprimir
          </button>
        </div>
      </div>

      <div className="card" data-testid="giro">
        <div className="rc-hd">
          <div>
            <div style={{ fontWeight: 800 }}>{usuario?.agencia ?? 'AMER Seguros'}</div>
            <div className="hint" style={{ fontSize: 12 }}>Giro de primas a la aseguradora</div>
          </div>
          <div style={{ textAlign: 'right' }}>
            <div className="hint">Comprobante de giro</div>
            <div className="rc-num mono" data-testid="giro-numero">{g.numero}</div>
            <div style={{ marginTop: 4 }} data-testid="giro-estado">
              <StatusBadge label={g.estado_texto} cls={claseDeGiro(g.estado)} />
            </div>
          </div>
        </div>

        {g.estado === 'anulado' && (
          <div className="rc-anulado" data-testid="giro-anulado">
            ANULADO{g.anulado_en ? ` el ${fechaIso(g.anulado_en)}` : ''}{g.anulado_por ? ` por ${g.anulado_por}` : ''} · Motivo: {g.motivo_anulacion}
          </div>
        )}

        <div className="fgrid" style={{ padding: '16px 22px' }}>
          <div>
            <div className="hint">Aseguradora</div>
            <div style={{ fontWeight: 700 }} data-testid="giro-aseguradora">{a.nombre}</div>
            <div className="mono hint" style={{ fontSize: 12 }}>NIT {a.nit}</div>
            {a.cuenta_bancaria && <div className="hint" style={{ fontSize: 12 }}>Cuenta {a.cuenta_bancaria}</div>}
          </div>
          <div style={{ textAlign: 'right' }}>
            <div className="hint">Fecha</div>
            <div style={{ fontWeight: 700 }}>{fechaDeDia(g.fecha)}</div>
            <div className="hint">
              Medio: <b data-testid="giro-medio">{g.medio_texto}</b> · Ref. <b className="mono" data-testid="giro-referencia">{g.referencia}</b>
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
                <th>Recibos</th>
                <th>Primas giradas</th>
                {conComision && <th>Comisión</th>}
              </tr>
            </thead>
            <tbody>
              {g.cuotas.map((c) => (
                <tr key={c.cuota_id} data-testid="giro-cuota">
                  <td className="mono">{c.poliza_numero}</td>
                  <td>
                    {c.cliente}
                    <div className="cli-doc mono">{c.documento}</div>
                  </td>
                  <td>{c.etiqueta}</td>
                  <td className="mono">{c.recibos.join(', ') || '—'}</td>
                  <td className="money" data-testid="giro-cuota-valor">{pesosConSigno(c.valor)}</td>
                  {conComision && <td className="money" data-testid="giro-cuota-comision">{pesosConSigno(-Number(c.comision))}</td>}
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr>
                <td colSpan={4} style={{ fontWeight: 700 }}>Primas{Number(g.saldo_a_favor) !== 0 && ` (incluye saldo a favor ${pesosConSigno(g.saldo_a_favor)})`}</td>
                <td className="money" style={{ fontWeight: 700 }} data-testid="giro-primas">{pesosConSigno(g.total_primas)}</td>
                {conComision && <td />}
              </tr>
              {conComision && (
                <tr>
                  <td colSpan={4} style={{ fontWeight: 700 }}>Comisión de la agencia descontada</td>
                  <td />
                  <td className="money" style={{ fontWeight: 700 }} data-testid="giro-comision">{pesosConSigno(-Number(g.total_comision))}</td>
                </tr>
              )}
              <tr>
                <td colSpan={conComision ? 5 : 4} style={{ fontWeight: 700 }}>
                  Valor girado{g.gira_neto && !conComision ? ' (neto de comisión)' : ''}
                </td>
                <td className="money rc-total" data-testid="giro-total">{pesos(g.valor)}</td>
              </tr>
            </tfoot>
          </table>
        </div>

        {g.observacion && <p className="hint" style={{ padding: '14px 22px 0', fontSize: 12.5 }} data-testid="giro-observacion">{g.observacion}</p>}
        <div className="rc-firma">
          <div>Registró: {g.registrado_por ?? '—'} · {fechaIso(g.registrado_en)}</div>
          <div>Recibido por la aseguradora</div>
        </div>
      </div>

      {anulando && (
        <ModalAnularGiro
          id={g.id}
          numero={g.numero}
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

function ModalAnularGiro({ id, numero, onCerrar, onListo }: { id: number; numero: string; onCerrar: () => void; onListo: () => void }) {
  const [motivo, setMotivo] = useState('');
  const [errores, setErrores] = useState<ErroresFormulario>(SIN_ERRORES);
  const [guardando, setGuardando] = useState(false);

  async function guardar() {
    setGuardando(true);
    setErrores(SIN_ERRORES);
    try {
      await anularGiro(id, motivo);
      onListo();
    } catch (fallo) {
      setErrores(erroresDe(fallo));
      setGuardando(false);
    }
  }

  return (
    <Modal title={`Anular el giro ${numero}`} onClose={onCerrar}>
      {errores.general !== null && <AvisoError mensaje={errores.general} testid="anular-giro-error" />}
      <p className="hint" style={{ marginBottom: 10, fontSize: 12.5 }}>
        Lo girado vuelve a quedar pendiente en las cuotas de la aseguradora. El giro no se borra: queda anulado con su motivo.
      </p>
      <div className="field">
        <label className="lbl" htmlFor="anular-giro-motivo">Motivo <span className="req">*</span></label>
        <textarea
          id="anular-giro-motivo"
          className="inp"
          rows={3}
          maxLength={300}
          value={motivo}
          onChange={(ev) => setMotivo(ev.target.value)}
          aria-invalid={errores.campos.motivo !== undefined}
          aria-describedby={errores.campos.motivo !== undefined ? 'anular-giro-motivo-error' : undefined}
          data-testid="anular-giro-motivo"
        />
        <ErrorCampo id="anular-giro-motivo" mensaje={errores.campos.motivo} />
      </div>
      <PieModal onCancelar={onCerrar} onGuardar={guardar} guardando={guardando} texto="Anular giro" testId="btn-confirmar-anular-giro" />
    </Modal>
  );
}
