import { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { listarAseguradoras } from '../../api/aseguradoras';
import { useConsulta } from '../../api/useConsulta';
import { LIMITE_BUSQUEDA } from '../../data/limites';

const POR_PAGINA = 10;

export default function AseguradorasListPage() {
  const navigate = useNavigate();
  const [tab, setTab] = useState<'activas' | 'inactivas'>('activas');
  const [search, setSearch] = useState('');
  const [pagina, setPagina] = useState(1);

  // La búsqueda la hace el API (nombre o NIT, con o sin puntos); las pestañas se separan aquí
  // para poder mostrar los dos conteos con una sola consulta.
  const { datos, error, cargando, recargar } = useConsulta(
    (signal) => listarAseguradoras({ q: search }, signal),
    [search],
  );

  const activas = useMemo(() => (datos ?? []).filter((a) => a.activa), [datos]);
  const inactivas = useMemo(() => (datos ?? []).filter((a) => !a.activa), [datos]);
  const visibles = tab === 'activas' ? activas : inactivas;
  const paginas = Math.max(1, Math.ceil(visibles.length / POR_PAGINA));
  const paginaActual = Math.min(pagina, paginas);
  const filas = visibles.slice((paginaActual - 1) * POR_PAGINA, paginaActual * POR_PAGINA);

  const cambiarTab = (nueva: typeof tab) => {
    setTab(nueva);
    setPagina(1);
  };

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
          <h1 className="h1">Aseguradoras</h1>
          <p className="psub">Compañías con las que operas</p>
        </div>
        <Link
          to="/configuracion/aseguradoras/nueva"
          className="btn btn-pri"
          data-testid="btn-crear-aseguradora"
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
            <path d="M12 5v14M5 12h14" />
          </svg>
          Crear aseguradora
        </Link>
      </div>

      <div className="tabs">
        <div
          className={`tab${tab === 'activas' ? ' on' : ''}`}
          onClick={() => cambiarTab('activas')}
          data-testid="tab-activas"
        >
          Activas<span className="tab-ct">{activas.length}</span>
        </div>
        <div
          className={`tab${tab === 'inactivas' ? ' on' : ''}`}
          onClick={() => cambiarTab('inactivas')}
          data-testid="tab-inactivas"
        >
          Inactivas<span className="tab-ct">{inactivas.length}</span>
        </div>
      </div>

      <div className="toolbar">
        <div className="tb-search" style={{ maxWidth: 320 }}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="11" cy="11" r="8" />
            <path d="M21 21l-4-4" />
          </svg>
          <input
            placeholder="Buscar nombre o NIT…"
            aria-label="Buscar aseguradora por nombre o NIT"
            maxLength={LIMITE_BUSQUEDA}
            data-testid="aseguradora-buscador"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPagina(1);
            }}
          />
        </div>
        <div style={{ flex: 1 }} />
        <button className="btn btn-sm" type="button">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8M16 6l-4-4-4 4M12 2v13" />
          </svg>
          Exportar
        </button>
      </div>

      {error !== null ? (
        <div className="card empty" data-testid="aseguradoras-error">
          {error.message}
          <div style={{ marginTop: 12 }}>
            <button className="btn btn-sm" type="button" onClick={recargar}>
              Reintentar
            </button>
          </div>
        </div>
      ) : datos === null && cargando ? (
        <div className="card empty">Cargando aseguradoras…</div>
      ) : visibles.length === 0 ? (
        <div className="card empty" data-testid="aseguradoras-vacio">
          {search.trim() !== ''
            ? 'Ninguna aseguradora coincide con la búsqueda'
            : tab === 'activas'
              ? 'No hay aseguradoras activas'
              : 'No hay aseguradoras inactivas'}
        </div>
      ) : (
        <>
          <div className="card tblwrap">
            <table className="tbl">
              <thead>
                <tr>
                  <th>Aseguradora</th>
                  <th>NIT</th>
                  <th>Email</th>
                  <th>Teléfono</th>
                  <th>Ramos</th>
                  <th style={{ width: 70 }} />
                </tr>
              </thead>
              <tbody>
                {filas.map((a) => (
                  <tr className="prow" key={a.id} data-testid="aseguradora-fila">
                    <td>
                      <div className="cli-row">
                        <div className="cav emp">{a.nombre.charAt(0).toUpperCase()}</div>
                        <div className="cli-nm" data-testid="aseguradora-nombre">{a.nombre}</div>
                      </div>
                    </td>
                    <td className="mono" data-testid="aseguradora-nit">{a.nit}</td>
                    <td>{a.email}</td>
                    <td data-testid="aseguradora-telefono">{a.telefono}</td>
                    <td>
                      <span className="pz-count" data-testid="aseguradora-ramos">{a.ramos}</span>
                    </td>
                    <td onClick={(e) => e.stopPropagation()}>
                      <div className="rowact">
                        <button
                          className="actbtn"
                          type="button"
                          aria-label={`Editar ${a.nombre}`}
                          data-testid="aseguradora-editar"
                          onClick={() => navigate(`/configuracion/aseguradoras/nueva?id=${a.id}`)}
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
          <div className="pager">
            <span>
              Mostrando {filas.length} de {visibles.length} aseguradoras
            </span>
            <div className="pg-btns">
              <button
                className="pgb"
                type="button"
                aria-label="Página anterior"
                disabled={paginaActual === 1}
                onClick={() => setPagina(paginaActual - 1)}
              >
                ‹
              </button>
              {Array.from({ length: paginas }, (_, i) => i + 1).map((n) => (
                <button
                  key={n}
                  className={`pgb${n === paginaActual ? ' on' : ''}`}
                  type="button"
                  onClick={() => setPagina(n)}
                >
                  {n}
                </button>
              ))}
              <button
                className="pgb"
                type="button"
                aria-label="Página siguiente"
                disabled={paginaActual === paginas}
                onClick={() => setPagina(paginaActual + 1)}
              >
                ›
              </button>
            </div>
          </div>
        </>
      )}
    </>
  );
}
