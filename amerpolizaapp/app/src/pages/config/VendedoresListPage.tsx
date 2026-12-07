import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { listarVendedores, pct } from '../../api/vendedores';
import { useConsulta } from '../../api/useConsulta';
import { initialsOf, agFlag } from '../../data/helpers';
import Tabs from '../../components/ui/Tabs';
import { usePuede } from '../../components/auth/permisos';
import { LIMITE_BUSQUEDA } from '../../data/limites';

type TabKey = 'activos' | 'inactivos';

/**
 * HU-017 — vendedores con su esquema de comisión, por pestaña y buscador (los filtra el API).
 * HU-041: columna «Cuenta» con la cuenta de usuario enlazada.
 */
export default function VendedoresListPage() {
  const navigate = useNavigate();
  // HU-049 D5: sin `comisiones.ver` (Cobros, Técnico) no se muestran el porcentaje ni la base.
  const veComisiones = usePuede()('comisiones.ver');
  const [tab, setTab] = useState<TabKey>('activos');
  const [search, setSearch] = useState('');

  const { datos, error, cargando, recargar } = useConsulta(
    (signal) => listarVendedores({ q: search, activo: tab === 'activos' }, signal),
    [search, tab],
  );
  const filas = datos?.resultados ?? [];
  const conteos = datos?.conteos;

  const tabs = [
    { key: 'activos', label: 'Activos', count: conteos ? String(conteos.activos) : '', testId: 'tab-activos' },
    { key: 'inactivos', label: 'Inactivos', count: conteos ? String(conteos.inactivos) : '', testId: 'tab-inactivos' },
  ];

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
          <h1 className="h1">Vendedores</h1>
          <p className="psub">Asesores y esquema de comisiones</p>
        </div>
        <Link to="/configuracion/vendedores/nuevo" className="btn btn-pri" data-testid="btn-crear-vendedor">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
            <path d="M12 5v14M5 12h14" />
          </svg>
          Crear vendedor
        </Link>
      </div>

      <Tabs tabs={tabs} active={tab} onChange={(k) => setTab(k as TabKey)} />

      <div className="toolbar">
        <div className="tb-search" style={{ maxWidth: 320 }}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="11" cy="11" r="8" />
            <path d="M21 21l-4-4" />
          </svg>
          <input
            placeholder="Buscar nombre o cédula…"
            aria-label="Buscar vendedor por nombre o documento"
            maxLength={LIMITE_BUSQUEDA}
            data-testid="vendedor-buscador"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
      </div>

      {error !== null ? (
        <div className="card empty" data-testid="vendedores-error">
          {error.message}
          <div style={{ marginTop: 12 }}>
            <button className="btn btn-sm" type="button" onClick={recargar}>
              Reintentar
            </button>
          </div>
        </div>
      ) : datos === null && cargando ? (
        <div className="card empty">Cargando vendedores…</div>
      ) : filas.length === 0 ? (
        <div className="card empty" data-testid="vendedores-vacio">
          {search.trim() !== ''
            ? 'Ningún vendedor coincide con la búsqueda'
            : tab === 'activos'
              ? 'No hay vendedores activos'
              : 'No hay vendedores inactivos.'}
        </div>
      ) : (
        <div className="card tblwrap">
          <table className="tbl">
            <thead>
              <tr>
                <th>Vendedor</th>
                <th>Cédula / NIT</th>
                {veComisiones && <th>% Comisión</th>}
                {veComisiones && <th>Comisión sobre</th>}
                <th>% Retención</th>
                <th>Tipo</th>
                <th>Es agencia</th>
                <th>Sede</th>
                <th>Cuenta</th>
                <th style={{ width: 60 }} />
              </tr>
            </thead>
            <tbody>
              {filas.map((v) => (
                <tr className="prow" key={v.id} data-testid="vendedor-fila">
                  <td>
                    <div className="cli-row">
                      <div className="cav">{initialsOf(v.nombre)}</div>
                      <div className="cli-nm" data-testid="vendedor-nombre">{v.nombre}</div>
                    </div>
                  </td>
                  <td className="mono" data-testid="vendedor-documento">{v.documento}</td>
                  {veComisiones && (
                    <td className="money" data-testid="vendedor-comision">
                      {pct(v.pct_comision ?? '0')}
                      {v.comisiones_por_anio ? ' · por año' : ''}
                    </td>
                  )}
                  {veComisiones && <td data-testid="vendedor-base">{v.base_comision_texto}</td>}
                  <td className="money">{pct(v.pct_retencion)}</td>
                  <td>
                    <span className={`tp ${v.tipo_persona === 'Jurídica' ? 'tp-emp' : 'tp-per'}`}>{v.tipo_persona}</span>
                  </td>
                  <td>
                    <span className={agFlag(v.es_agencia)} data-testid="vendedor-agencia" aria-label={v.es_agencia ? 'Es agencia' : 'No es agencia'}>
                      <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3">
                        <path d="M20 6L9 17l-5-5" />
                      </svg>
                    </span>
                  </td>
                  <td data-testid="vendedor-sede">{v.sede}</td>
                  <td data-testid="vendedor-col-cuenta">
                    {v.usuario ?? <span className="hint">Sin cuenta</span>}
                  </td>
                  <td onClick={(e) => e.stopPropagation()}>
                    <div className="rowact">
                      <button
                        className="actbtn"
                        type="button"
                        aria-label={`Editar ${v.nombre}`}
                        data-testid="vendedor-editar"
                        onClick={() => navigate(`/configuracion/vendedores/nuevo?id=${v.id}`)}
                      >
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                          <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
                          <path d="M18.5 2.5a2.12 2.12 0 0 1 3 3L12 15l-4 1 1-4z" />
                        </svg>
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
