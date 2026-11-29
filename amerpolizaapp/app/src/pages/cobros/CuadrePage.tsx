/** HU-034 — detalle imprimible de un cuadre de caja cerrado (`/cobros/cuadres/:id`). */

import { Link, useNavigate, useParams } from 'react-router-dom';
import { fechaIso } from '../../api/expediente';
import { fechaDeDia } from '../../api/polizas';
import { claseDeRecibo, obtenerCuadre, pesosConSigno, textoDiferencia } from '../../api/recibos';
import { useConsulta } from '../../api/useConsulta';
import StatusBadge from '../../components/ui/StatusBadge';
import { pesos } from '../../data/helpers';

export default function CuadrePage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const cuadreId = Number(id);
  const valido = Number.isInteger(cuadreId) && cuadreId > 0;
  const { datos: c, error } = useConsulta((signal) => obtenerCuadre(cuadreId, signal), [cuadreId], { activa: valido });

  if (!valido || error?.estado === 404) {
    return (
      <div className="card empty" data-testid="cuadre-no-encontrado">
        Cuadre no encontrado
        <div style={{ marginTop: 12 }}>
          <Link to="/cobros/recibos" className="btn btn-sm">Volver a Recibos y caja</Link>
        </div>
      </div>
    );
  }
  if (error !== null) return <div className="card empty">{error.message}</div>;
  if (c === null) return <div className="card empty">Cargando cuadre…</div>;

  return (
    <>
      <div className="det-back no-print" onClick={() => navigate('/cobros/recibos')} role="link">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        Volver a Recibos y caja
      </div>
      <div className="pagehd">
        <div>
          <h1 className="h1">
            Cuadre de caja · {c.sede} · {fechaDeDia(c.fecha)}{' '}
            <span data-testid="cuadre-estado"><StatusBadge label={c.estado} cls="st-off" /></span>
          </h1>
          <p className="psub">
            Cerrado{c.cerrado_por ? ` por ${c.cerrado_por}` : ''} el {fechaIso(c.cerrado_en)}
          </p>
        </div>
        <button className="btn btn-pri no-print" type="button" onClick={() => window.print()} data-testid="btn-imprimir-cuadre">
          Imprimir
        </button>
      </div>

      <div className="det-grid" style={{ marginBottom: 18 }}>
        <div className="card tblwrap">
          <table className="tbl tbl-pol tbl-cob">
            <thead>
              <tr>
                <th>Medio</th>
                <th>Recibos</th>
                <th>Recibido</th>
                <th>Anulado</th>
                <th>Neto</th>
              </tr>
            </thead>
            <tbody>
              {c.por_medio.map((m) => (
                <tr key={m.medio} data-testid="cuadre-medio">
                  <td>{m.medio_texto}</td>
                  <td>{m.recibos}</td>
                  <td className="money">{pesos(m.recibido)}</td>
                  <td className="money">{Number(m.anulado) === 0 ? '—' : pesosConSigno(-Number(m.anulado))}</td>
                  <td className="money" data-testid="cuadre-medio-neto">{pesosConSigno(m.neto)}</td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr>
                <td style={{ fontWeight: 700 }}>Total</td>
                <td />
                <td className="money" style={{ fontWeight: 700 }}>{pesos(c.total_recibido)}</td>
                <td className="money" style={{ fontWeight: 700 }}>{Number(c.total_anulado) === 0 ? '—' : pesosConSigno(-Number(c.total_anulado))}</td>
                <td className="money" style={{ fontWeight: 700 }}>{pesosConSigno(c.total_neto)}</td>
              </tr>
            </tfoot>
          </table>
        </div>
        <div className="card side-card" data-testid="cuadre-efectivo">
          <div className="sc-hd">Efectivo</div>
          <div className="kv"><span className="k">Esperado</span><span className="v money" data-testid="cuadre-esperado">{pesosConSigno(c.efectivo_esperado)}</span></div>
          <div className="kv"><span className="k">Contado</span><span className="v money" data-testid="cuadre-contado">{pesos(c.efectivo_contado)}</span></div>
          <div className="kv">
            <span className="k" style={{ fontWeight: 700, color: 'var(--ink)' }}>{textoDiferencia(c.diferencia)}</span>
            <span className="v money" data-testid="cuadre-diferencia">{pesosConSigno(c.diferencia)}</span>
          </div>
          {c.observacion && <div className="kv" data-testid="cuadre-observacion"><span className="k">{c.observacion}</span></div>}
        </div>
      </div>

      <div className="card tblwrap">
        <table className="tbl tbl-pol tbl-cob">
          <thead>
            <tr>
              <th>Recibo</th>
              <th>Fecha</th>
              <th>Cliente</th>
              <th>Medio</th>
              <th>Valor</th>
              <th>Estado</th>
            </tr>
          </thead>
          <tbody>
            {[...c.recibos, ...c.anulaciones.map((a) => ({ ...a, anulacionPosterior: true }))].map((r) => (
              <tr key={`${r.id}-${'anulacionPosterior' in r ? 'a' : 'r'}`} data-testid="cuadre-recibo">
                <td><Link to={`/cobros/recibos/${r.id}`} className="pnum mono">{r.numero}</Link></td>
                <td className="nowrap">{fechaDeDia(r.fecha)}</td>
                <td>{r.cliente}</td>
                <td>{r.medio_texto}</td>
                <td className="money">
                  {'anulacionPosterior' in r ? pesosConSigno(-Number(r.valor)) : r.estado === 'anulado' ? <s>{pesos(r.valor)}</s> : pesos(r.valor)}
                </td>
                <td>
                  <StatusBadge label={'anulacionPosterior' in r ? 'Anulación posterior' : r.estado_texto} cls={claseDeRecibo(r.estado)} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
