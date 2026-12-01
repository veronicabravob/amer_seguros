/**
 * HU-035 — Cobros → Por pagar a aseguradoras (`giros.registrar`).
 *
 * Saldos por aseguradora (recibido por AMER, girado, saldo, cuotas por girar y pago más antiguo):
 * cada fila abre el detalle donde se registra el giro. Debajo, el historial de giros con filtro por
 * aseguradora y `.pager`; cada giro abre su comprobante imprimible. Tablas `.tbl` sin
 * desplazamiento horizontal desde 1280 px.
 */

import { Link, useNavigate } from 'react-router-dom';
import { paginasVisibles } from '../../api/clientes';
import { claseDeGiro, listarGiros, obtenerPorPagar } from '../../api/giros';
import { fechaDeDia } from '../../api/polizas';
import { pesosConSigno } from '../../api/recibos';
import { useConsulta } from '../../api/useConsulta';
import { usePuede } from '../../components/auth/permisos';
import FiltroMultiple from '../../components/filtros/FiltroMultiple';
import LimpiarFiltros from '../../components/filtros/LimpiarFiltros';
import { claveDe, comoOpciones, contarActivos, todos } from '../../components/filtros/seleccion';
import { useSeleccionEnUrl } from '../../components/filtros/useSeleccionEnUrl';
import StatusBadge from '../../components/ui/StatusBadge';
import { pesos } from '../../data/helpers';
import CobrosTabs from './CobrosTabs';

export default function PorPagarPage() {
  return (
    <>
      <div className="pagehd">
        <div>
          <h1 className="h1">Cobros</h1>
          <p className="psub">Primas que recibió AMER y debe girar a cada aseguradora</p>
        </div>
      </div>
      <CobrosTabs activa="por-pagar" />
      <SaldosPorAseguradora />
      <HistorialGiros />
    </>
  );
}

function SaldosPorAseguradora() {
  const navigate = useNavigate();
  const { datos, error, recargar } = useConsulta((signal) => obtenerPorPagar(signal), []);

  if (error !== null) {
    return (
      <div className="card empty" style={{ marginBottom: 18 }} data-testid="por-pagar-error">
        {error.message}
        <div style={{ marginTop: 12 }}>
          <button className="btn btn-sm" type="button" onClick={recargar}>Reintentar</button>
        </div>
      </div>
    );
  }
  if (datos === null) return <div className="card empty" style={{ marginBottom: 18 }}>Cargando saldos…</div>;

  return (
    <div className="card" style={{ marginBottom: 18 }} data-testid="por-pagar">
      <div className="sc-hd" style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
        <span style={{ flex: 1 }}>Saldos por aseguradora</span>
        <span className="hint" style={{ fontSize: 12 }}>
          Por girar <b className="money" data-testid="por-pagar-total">{pesosConSigno(datos.totales.saldo)}</b> · {datos.totales.cuotas}{' '}
          cuota{datos.totales.cuotas === 1 ? '' : 's'}
        </span>
      </div>
      {datos.resultados.length === 0 ? (
        <div className="empty" style={{ padding: 30 }} data-testid="por-pagar-vacio">
          AMER no ha recibido pagos que deba girar a las aseguradoras
        </div>
      ) : (
        <div className="tblwrap">
          <table className="tbl tbl-pol tbl-cob">
            <thead>
              <tr>
                <th>Aseguradora</th>
                <th>Recibido por AMER</th>
                <th>Girado</th>
                <th>Saldo por girar</th>
                <th>Cuotas</th>
                <th>Pago más antiguo</th>
                <th style={{ width: 50 }} />
              </tr>
            </thead>
            <tbody>
              {datos.resultados.map((a) => (
                <tr key={a.aseguradora_id} className="prow" onClick={() => navigate(`/cobros/por-pagar/${a.aseguradora_id}`)} data-testid="por-pagar-fila">
                  <td>
                    <Link
                      to={`/cobros/por-pagar/${a.aseguradora_id}`}
                      className="cli-nm"
                      style={{ textDecoration: 'none', color: 'inherit' }}
                      onClick={(e) => e.stopPropagation()}
                      data-testid="por-pagar-aseguradora"
                    >
                      {a.aseguradora}
                    </Link>
                    <div className="cli-doc mono">
                      {a.nit}
                      {a.gira_neto && <> · <span data-testid="por-pagar-gira-neto">Gira neto</span></>}
                    </div>
                  </td>
                  <td className="money" data-testid="por-pagar-recibido">{pesos(a.recibido)}</td>
                  <td className="money" data-testid="por-pagar-girado">{pesos(a.girado)}</td>
                  <td className="money" data-testid="por-pagar-saldo">
                    {pesosConSigno(a.saldo)}
                    {a.gira_neto && Number(a.neto) !== Number(a.saldo) && <div className="cli-doc">Neto {pesosConSigno(a.neto)}</div>}
                    {Number(a.a_favor) < 0 && <div className="cli-doc">A favor {pesosConSigno(a.a_favor)}</div>}
                  </td>
                  <td data-testid="por-pagar-cuotas">{a.cuotas}</td>
                  <td className="nowrap">{a.desde === null ? '—' : fechaDeDia(a.desde)}</td>
                  <td>
                    <span className="actbtn" aria-hidden="true">›</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function HistorialGiros() {
  const navigate = useNavigate();
  // HU-020 RN-2: la columna de comisión sólo existe con `comisiones.ver`.
  const veComisiones = usePuede()('comisiones.ver');
  // HU-047: filtro de aseguradoras múltiple y página en la URL.
  const { seleccion: aseguradora, pagina, setSeleccion: setAseguradora, setPagina } = useSeleccionEnUrl('aseguradora');
  const { datos, error } = useConsulta((signal) => listarGiros(aseguradora, pagina, signal), [claveDe(aseguradora), pagina]);
  const filas = datos?.resultados ?? [];
  const paginaActual = datos?.pagina ?? 1;
  const paginas = datos?.paginas ?? 1;

  return (
    <>
      <div className="toolbar">
        <div className="h1" style={{ fontSize: 16 }}>Giros registrados</div>
        <div style={{ flex: 1 }} />
        <div className="selctl">
          <FiltroMultiple
            etiqueta="Aseguradora"
            todos="Todas las aseguradoras"
            plural="aseguradoras"
            opciones={comoOpciones(datos?.aseguradoras ?? [])}
            valor={aseguradora}
            onChange={setAseguradora}
            testId="giros-filtro-aseguradora"
          />
        </div>
        <LimpiarFiltros activos={contarActivos(aseguradora)} onLimpiar={() => setAseguradora(todos())} />
      </div>
      {error !== null ? (
        <div className="card empty">{error.message}</div>
      ) : datos === null ? (
        <div className="card empty">Cargando giros…</div>
      ) : filas.length === 0 ? (
        <div className="card empty" data-testid="giros-vacio">Aún no hay giros registrados</div>
      ) : (
        <>
          <div className="card tblwrap">
            <table className="tbl tbl-pol tbl-cob">
              <thead>
                <tr>
                  <th>Giro</th>
                  <th>Fecha</th>
                  <th>Aseguradora</th>
                  <th>Medio y referencia</th>
                  <th>Primas</th>
                  {veComisiones && <th>Comisión</th>}
                  <th>Valor</th>
                  <th>Estado</th>
                </tr>
              </thead>
              <tbody>
                {filas.map((g) => (
                  <tr key={g.id} className="prow" onClick={() => navigate(`/cobros/giros/${g.id}`)} data-testid="giro-fila">
                    <td>
                      <Link to={`/cobros/giros/${g.id}`} className="pnum mono" onClick={(e) => e.stopPropagation()} data-testid="giro-numero">
                        {g.numero}
                      </Link>
                    </td>
                    <td className="nowrap">{fechaDeDia(g.fecha)}</td>
                    <td data-testid="giro-aseguradora">{g.aseguradora}</td>
                    <td>
                      {g.medio_texto}
                      <div className="cli-doc mono">{g.referencia}</div>
                    </td>
                    <td className="money">{pesos(g.total_primas)}</td>
                    {veComisiones && (
                      <td className="money">{Number(g.total_comision ?? 0) === 0 ? '—' : pesosConSigno(-Number(g.total_comision))}</td>
                    )}
                    <td className="money" data-testid="giro-valor">{g.estado === 'anulado' ? <s>{pesos(g.valor)}</s> : pesos(g.valor)}</td>
                    <td data-testid="giro-estado"><StatusBadge label={g.estado_texto} cls={claseDeGiro(g.estado)} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="pager">
            <span>Mostrando {filas.length} de {datos.total} giros</span>
            <div className="pg-btns">
              <button className="pgb" type="button" aria-label="Página anterior" disabled={paginaActual <= 1} onClick={() => setPagina(paginaActual - 1)}>‹</button>
              {paginasVisibles(paginaActual, paginas).map((n) => (
                <button key={n} className={`pgb${n === paginaActual ? ' on' : ''}`} type="button" onClick={() => setPagina(n)}>{n}</button>
              ))}
              <button className="pgb" type="button" aria-label="Página siguiente" disabled={paginaActual >= paginas} onClick={() => setPagina(paginaActual + 1)}>›</button>
            </div>
          </div>
        </>
      )}
    </>
  );
}
