import { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { fechaCorta, listarRamos } from '../../api/ramos';
import { useConsulta } from '../../api/useConsulta';
import { agFlag } from '../../data/helpers';
import { LIMITE_BUSQUEDA } from '../../data/limites';

const POR_PAGINA = 10;

export default function RamosListPage() {
  const navigate = useNavigate();
  const [tab, setTab] = useState<'activos' | 'inactivos'>('activos');
  const [search, setSearch] = useState('');
  const [pagina, setPagina] = useState(1);

  // El API busca por subramo, ramo principal o aseguradora; las pestañas se separan aquí.
  const { datos, error, cargando, recargar } = useConsulta(
    (signal) => listarRamos({ q: search }, signal),
    [search],
  );

  const activos = useMemo(() => (datos ?? []).filter((r) => r.activo), [datos]);
  const inactivos = useMemo(() => (datos ?? []).filter((r) => !r.activo), [datos]);
  const visibles = tab === 'activos' ? activos : inactivos;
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
          <h1 className="h1">Ramos</h1>
          <p className="psub">Líneas de negocio y subramos</p>
        </div>
        <Link to="/configuracion/ramos/nuevo" className="btn btn-pri" data-testid="btn-crear-ramo">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
            <path d="M12 5v14M5 12h14" />
          </svg>
          Crear ramo
        </Link>
      </div>

      <div className="tabs">
        <div
          className={`tab${tab === 'activos' ? ' on' : ''}`}
          onClick={() => cambiarTab('activos')}
          data-testid="tab-activos"
        >
          Activos<span className="tab-ct">{activos.length}</span>
        </div>
        <div
          className={`tab${tab === 'inactivos' ? ' on' : ''}`}
          onClick={() => cambiarTab('inactivos')}
          data-testid="tab-inactivos"
        >
          Inactivos<span className="tab-ct">{inactivos.length}</span>
        </div>
      </div>

      <div className="toolbar">
        <div className="tb-search" style={{ maxWidth: 320 }}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="11" cy="11" r="8" />
            <path d="M21 21l-4-4" />
          </svg>
          <input
            placeholder="Buscar ramo o aseguradora…"
            aria-label="Buscar por ramo o aseguradora"
            maxLength={LIMITE_BUSQUEDA}
            data-testid="ramo-buscador"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPagina(1);
            }}
          />
        </div>
      </div>

      {error !== null ? (
        <div className="card empty" data-testid="ramos-error">
          {error.message}
          <div style={{ marginTop: 12 }}>
            <button className="btn btn-sm" type="button" onClick={recargar}>
              Reintentar
            </button>
          </div>
        </div>
      ) : datos === null && cargando ? (
        <div className="card empty">Cargando ramos…</div>
      ) : visibles.length === 0 ? (
        <div className="card empty" data-testid="ramos-vacio">
          {search.trim() !== ''
            ? 'Ningún ramo coincide con la búsqueda'
            : tab === 'activos'
              ? 'No hay ramos activos'
              : 'No hay ramos inactivos'}
        </div>
      ) : (
        <>
          <div className="card tblwrap">
            <table className="tbl">
              <thead>
                <tr>
                  <th>Nombre</th>
                  <th>Aseguradoras</th>
                  <th>IVA en gastos</th>
                  <th>Fecha de creación</th>
                  <th style={{ width: 70 }}>Acción</th>
                </tr>
              </thead>
              <tbody>
                {filas.map((r) => (
                  <tr className="prow" key={r.id} data-testid="ramo-fila">
                    <td>
                      <div className="cli-nm" data-testid="ramo-nombre">{r.subramo}</div>
                      <div className="psub" style={{ fontSize: 11.5 }} data-testid="ramo-principal">
                        {r.ramo_principal}
                      </div>
                    </td>
                    <td>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <span data-testid="ramo-aseguradora">
                          {r.aseguradora_principal ?? 'Sin aseguradoras'}
                        </span>
                        {r.adicionales > 0 && (
                          <span
                            className="pz-count"
                            style={{ minWidth: 'auto', height: 20, fontSize: 11 }}
                            data-testid="ramo-mas"
                          >
                            +{r.adicionales}
                          </span>
                        )}
                      </div>
                    </td>
                    <td>
                      <span
                        className={agFlag(r.calcular_iva_gastos)}
                        data-testid="ramo-iva"
                        data-activo={r.calcular_iva_gastos}
                        aria-label={r.calcular_iva_gastos ? 'Calcula IVA a gastos' : 'Sin IVA a gastos'}
                      >
                        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3">
                          <path d="M20 6L9 17l-5-5" />
                        </svg>
                      </span>
                    </td>
                    <td data-testid="ramo-fecha">{fechaCorta(r.creado_en)}</td>
                    <td onClick={(e) => e.stopPropagation()}>
                      <div className="rowact">
                        <button
                          className="actbtn"
                          type="button"
                          aria-label={`Editar ${r.subramo}`}
                          data-testid="ramo-editar"
                          onClick={() => navigate(`/configuracion/ramos/nuevo?id=${r.id}`)}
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
              Mostrando {filas.length} de {visibles.length} ramos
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
