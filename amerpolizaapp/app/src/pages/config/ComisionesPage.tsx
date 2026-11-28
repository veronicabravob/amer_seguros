import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { consultarPeriodo, periodoDelMes, retencionesVendedor } from '../../api/comisiones';
import { fechaDeDia, porcentaje } from '../../api/polizas';
import { useConsulta } from '../../api/useConsulta';
import { listarVendedores } from '../../api/vendedores';
import { pesos } from '../../data/helpers';

/**
 * HU-018 CA-4 — "Comisiones por vendedor" (`/configuracion/comisiones`, sólo `comisiones.ver`).
 *
 * Pólizas del vendedor expedidas en el rango (RN-2) con su comisión congelada y el total del
 * periodo. El rango invertido lo rechaza el API (422) y se muestra junto a las fechas.
 */
export default function ComisionesPage() {
  const navigate = useNavigate();
  const inicial = periodoDelMes();
  const [vendedor, setVendedor] = useState<number | null>(null);
  const [desde, setDesde] = useState(inicial.desde);
  const [hasta, setHasta] = useState(inicial.hasta);

  // Activos e inactivos: un inactivo pudo cobrar comisiones en el periodo.
  const vendedores = useConsulta((signal) => listarVendedores({}, signal), []);
  const lista = useMemo(() => vendedores.datos?.resultados ?? [], [vendedores.datos]);
  useEffect(() => {
    if (vendedor === null && lista.length > 0) setVendedor(lista[0].id);
  }, [lista, vendedor]);

  const listo = vendedor !== null && desde !== '' && hasta !== '';
  const consulta = useConsulta(
    (signal) => consultarPeriodo({ vendedor: vendedor ?? 0, desde, hasta }, signal),
    [vendedor, desde, hasta],
    { activa: listo },
  );
  const datos = consulta.datos;

  return (
    <>
      <div className="det-back" onClick={() => navigate('/configuracion')}>
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        Volver a configuración
      </div>

      <div className="pagehd">
        <div>
          <h1 className="h1">Comisiones por vendedor</h1>
          <p className="psub">Comisión liquidada de cada póliza, por fecha de expedición</p>
        </div>
      </div>

      <div className="toolbar">
        <div className="selctl">
          <select
            className="sel"
            aria-label="Vendedor"
            data-testid="comisiones-vendedor"
            value={vendedor ?? ''}
            onChange={(e) => setVendedor(Number(e.target.value))}
          >
            {lista.map((v) => (
              <option key={v.id} value={v.id}>
                {v.nombre}
                {v.activo ? '' : ' (inactivo)'}
              </option>
            ))}
          </select>
        </div>
        <label className="lbl" htmlFor="comisiones-desde" style={{ margin: 0 }}>Desde</label>
        <input
          id="comisiones-desde"
          className="inp"
          type="date"
          style={{ width: 170 }}
          value={desde}
          onChange={(e) => setDesde(e.target.value)}
          data-testid="comisiones-desde"
        />
        <label className="lbl" htmlFor="comisiones-hasta" style={{ margin: 0 }}>Hasta</label>
        <input
          id="comisiones-hasta"
          className="inp"
          type="date"
          style={{ width: 170 }}
          value={hasta}
          onChange={(e) => setHasta(e.target.value)}
          data-testid="comisiones-hasta"
        />
      </div>

      {vendedores.error !== null ? (
        <div className="card empty" data-testid="comisiones-error">{vendedores.error.message}</div>
      ) : consulta.error !== null ? (
        <div className="card empty" data-testid="comisiones-error">
          {consulta.error.message}
          {consulta.error.estado !== 422 && (
            <div style={{ marginTop: 12 }}>
              <button className="btn btn-sm" type="button" onClick={consulta.recargar}>
                Reintentar
              </button>
            </div>
          )}
        </div>
      ) : !listo || datos === null ? (
        <div className="card empty">{lista.length === 0 && !vendedores.cargando ? 'No hay vendedores registrados' : 'Cargando comisiones…'}</div>
      ) : datos.polizas.length === 0 ? (
        <div className="card empty" data-testid="comisiones-vacio">
          {datos.vendedor.nombre} no tiene pólizas expedidas entre el {fechaDeDia(datos.desde)} y el {fechaDeDia(datos.hasta)}.
        </div>
      ) : (
        <div className="card tblwrap">
          <table className="tbl">
            <thead>
              <tr>
                <th>Póliza</th>
                <th>Cliente</th>
                <th>Expedición</th>
                <th>Comisión agencia</th>
                <th>Base</th>
                <th>% Vendedor</th>
                <th>Comisión bruta</th>
                <th>Retenciones</th>
                <th>Neto</th>
              </tr>
            </thead>
            <tbody>
              {datos.polizas.map((p) => (
                <tr className="prow" key={p.id} data-testid="comision-fila">
                  <td className="mono">
                    <Link to={`/polizas/${p.id}`} data-testid="comision-numero">{p.numero}</Link>
                    {p.renovacion && <span className="tag-ren">RENOV</span>}
                  </td>
                  <td>{p.cliente}</td>
                  <td>{p.fecha_expedicion ? fechaDeDia(p.fecha_expedicion) : '—'}</td>
                  <td className="money">{pesos(p.comision_agencia)}</td>
                  <td>{p.base_texto}</td>
                  <td className="money">{porcentaje(p.pct_comision)}</td>
                  <td className="money" data-testid="comision-bruta">{pesos(p.valor_comision)}</td>
                  <td className="money">{pesos(retencionesVendedor(p))}</td>
                  <td className="money" data-testid="comision-neto">{pesos(p.neto)}</td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr data-testid="comisiones-total">
                <td colSpan={6} style={{ fontWeight: 700 }}>
                  Total del periodo · {datos.cantidad} {datos.cantidad === 1 ? 'póliza' : 'pólizas'}
                </td>
                <td className="money" style={{ fontWeight: 700 }} data-testid="comisiones-total-bruta">
                  {pesos(datos.totales.valor_comision)}
                </td>
                <td className="money" style={{ fontWeight: 700 }}>
                  {pesos(Number(datos.totales.valor_retencion) + Number(datos.totales.valor_retencion_ica))}
                </td>
                <td className="money" style={{ fontWeight: 700 }} data-testid="comisiones-total-neto">
                  {pesos(datos.totales.neto)}
                </td>
              </tr>
            </tfoot>
          </table>
        </div>
      )}
    </>
  );
}
