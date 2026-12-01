/**
 * HU-036 — Cobros → Comisiones por cobrar (`comisiones.cobrar`, sólo el Administrador).
 *
 * Comisiones por aseguradora (causada por lo pagado, cobrada —con lo retenido en giros netos—,
 * por cobrar, cuotas y pago más antiguo): cada fila abre el detalle por póliza y cuota donde se
 * registra el pago. Debajo, el historial de pagos de comisiones con filtro por aseguradora y
 * `.pager`; cada pago abre su comprobante imprimible. Tablas `.tbl` sin desplazamiento horizontal
 * desde 1280 px.
 */

import { Link, useNavigate } from 'react-router-dom';
import { paginasVisibles } from '../../api/clientes';
import { listarPagosComision, obtenerComisionesPorCobrar } from '../../api/comisionesPorCobrar';
import { claseDeGiro } from '../../api/giros';
import { fechaDeDia } from '../../api/polizas';
import { pesosConSigno } from '../../api/recibos';
import { useConsulta } from '../../api/useConsulta';
import FiltroMultiple from '../../components/filtros/FiltroMultiple';
import LimpiarFiltros from '../../components/filtros/LimpiarFiltros';
import { claveDe, comoOpciones, contarActivos, todos } from '../../components/filtros/seleccion';
import { useSeleccionEnUrl } from '../../components/filtros/useSeleccionEnUrl';
import StatusBadge from '../../components/ui/StatusBadge';
import { pesos } from '../../data/helpers';
import CobrosTabs from './CobrosTabs';

export default function ComisionesPorCobrarPage() {
  return (
    <>
      <div className="pagehd">
        <div>
          <h1 className="h1">Cobros</h1>
          <p className="psub">Comisiones que las aseguradoras le deben a AMER por las primas ya pagadas</p>
        </div>
      </div>
      <CobrosTabs activa="comisiones" />
      <ComisionesPorAseguradora />
      <HistorialPagos />
    </>
  );
}

function ComisionesPorAseguradora() {
  const navigate = useNavigate();
  const { datos, error, recargar } = useConsulta((signal) => obtenerComisionesPorCobrar(signal), []);

  if (error !== null) {
    return (
      <div className="card empty" style={{ marginBottom: 18 }} data-testid="comisiones-error">
        {error.message}
        <div style={{ marginTop: 12 }}>
          <button className="btn btn-sm" type="button" onClick={recargar}>Reintentar</button>
        </div>
      </div>
    );
  }
  if (datos === null) return <div className="card empty" style={{ marginBottom: 18 }}>Cargando comisiones…</div>;

  return (
    <div className="card" style={{ marginBottom: 18 }} data-testid="comisiones">
      <div className="sc-hd" style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
        <span style={{ flex: 1 }}>Comisiones por aseguradora</span>
        <span className="hint" style={{ fontSize: 12 }}>
          Por cobrar <b className="money" data-testid="comisiones-total">{pesosConSigno(datos.totales.por_cobrar)}</b> · {datos.totales.cuotas}{' '}
          cuota{datos.totales.cuotas === 1 ? '' : 's'}
        </span>
      </div>
      {datos.resultados.length === 0 ? (
        <div className="empty" style={{ padding: 30 }} data-testid="comisiones-vacio">
          Aún no hay cuotas pagadas que causen comisión
        </div>
      ) : (
        <div className="tblwrap">
          <table className="tbl tbl-pol tbl-cob">
            <thead>
              <tr>
                <th>Aseguradora</th>
                <th>Causada</th>
                <th>Cobrada</th>
                <th>Por cobrar</th>
                <th>Cuotas</th>
                <th>Pago más antiguo</th>
                <th style={{ width: 50 }} />
              </tr>
            </thead>
            <tbody>
              {datos.resultados.map((a) => (
                <tr key={a.aseguradora_id} className="prow" onClick={() => navigate(`/cobros/comisiones/${a.aseguradora_id}`)} data-testid="comisiones-fila">
                  <td>
                    <Link
                      to={`/cobros/comisiones/${a.aseguradora_id}`}
                      className="cli-nm"
                      style={{ textDecoration: 'none', color: 'inherit' }}
                      onClick={(e) => e.stopPropagation()}
                      data-testid="comisiones-aseguradora"
                    >
                      {a.aseguradora}
                    </Link>
                    <div className="cli-doc mono">
                      {a.nit}
                      {a.gira_neto && <> · Gira neto</>}
                    </div>
                  </td>
                  <td className="money" data-testid="comisiones-causada">{pesosConSigno(a.causada)}</td>
                  <td className="money" data-testid="comisiones-cobrada">
                    {pesosConSigno(a.cobrada)}
                    {Number(a.cobrada_giros) !== 0 && <div className="cli-doc" data-testid="comisiones-cobrada-giros">En giros netos {pesosConSigno(a.cobrada_giros)}</div>}
                  </td>
                  <td className="money" data-testid="comisiones-por-cobrar">
                    {pesosConSigno(a.por_cobrar)}
                    {Number(a.cobrado_de_mas) < 0 && <div className="cli-doc">Cobrado de más {pesosConSigno(a.cobrado_de_mas)}</div>}
                  </td>
                  <td data-testid="comisiones-cuotas">{a.cuotas}</td>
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

function HistorialPagos() {
  const navigate = useNavigate();
  // HU-047: filtro de aseguradoras múltiple y página en la URL.
  const { seleccion: aseguradora, pagina, setSeleccion: setAseguradora, setPagina } = useSeleccionEnUrl('aseguradora');
  const { datos, error } = useConsulta((signal) => listarPagosComision(aseguradora, pagina, signal), [claveDe(aseguradora), pagina]);
  const filas = datos?.resultados ?? [];
  const paginaActual = datos?.pagina ?? 1;
  const paginas = datos?.paginas ?? 1;

  return (
    <>
      <div className="toolbar">
        <div className="h1" style={{ fontSize: 16 }}>Pagos de comisiones recibidos</div>
        <div style={{ flex: 1 }} />
        <div className="selctl">
          <FiltroMultiple
            etiqueta="Aseguradora"
            todos="Todas las aseguradoras"
            plural="aseguradoras"
            opciones={comoOpciones(datos?.aseguradoras ?? [])}
            valor={aseguradora}
            onChange={setAseguradora}
            testId="pagos-comision-filtro-aseguradora"
          />
        </div>
        <LimpiarFiltros activos={contarActivos(aseguradora)} onLimpiar={() => setAseguradora(todos())} />
      </div>
      {error !== null ? (
        <div className="card empty">{error.message}</div>
      ) : datos === null ? (
        <div className="card empty">Cargando pagos…</div>
      ) : filas.length === 0 ? (
        <div className="card empty" data-testid="pagos-comision-vacio">Aún no hay pagos de comisiones registrados</div>
      ) : (
        <>
          <div className="card tblwrap">
            <table className="tbl tbl-pol tbl-cob">
              <thead>
                <tr>
                  <th>Pago</th>
                  <th>Fecha</th>
                  <th>Aseguradora</th>
                  <th>Medio y referencia</th>
                  <th>Retenciones</th>
                  <th>Valor</th>
                  <th>Estado</th>
                </tr>
              </thead>
              <tbody>
                {filas.map((p) => (
                  <tr key={p.id} className="prow" onClick={() => navigate(`/cobros/pagos-comision/${p.id}`)} data-testid="pago-comision-fila">
                    <td>
                      <Link to={`/cobros/pagos-comision/${p.id}`} className="pnum mono" onClick={(e) => e.stopPropagation()} data-testid="pago-comision-numero">
                        {p.numero}
                      </Link>
                    </td>
                    <td className="nowrap">{fechaDeDia(p.fecha)}</td>
                    <td data-testid="pago-comision-aseguradora">{p.aseguradora}</td>
                    <td>
                      {p.medio_texto}
                      <div className="cli-doc mono">{p.referencia}</div>
                    </td>
                    <td className="money">{Number(p.retenciones) === 0 ? '—' : pesos(p.retenciones)}</td>
                    <td className="money" data-testid="pago-comision-valor">{p.estado === 'anulado' ? <s>{pesos(p.valor)}</s> : pesos(p.valor)}</td>
                    <td data-testid="pago-comision-estado"><StatusBadge label={p.estado_texto} cls={claseDeGiro(p.estado)} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="pager">
            <span>Mostrando {filas.length} de {datos.total} pagos</span>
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
