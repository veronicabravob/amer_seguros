import { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { paginasVisibles } from '../../api/clientes';
import {
  claseDeVigencia,
  colorDeVigencia,
  escribirListado,
  fechaDeDia,
  leerListado,
  listarPolizas,
  type ChipPoliza,
  type EstadoListado,
  type PolizaFila,
} from '../../api/polizas';
import { useConsulta } from '../../api/useConsulta';
import { useBusquedaAplicada } from '../../context/useBusquedaAplicada';
import { useGlobalSearch } from '../../context/useGlobalSearch';
import { fmt } from '../../data/helpers';
import Chips from '../../components/ui/Chips';
import { usePuede } from '../../components/auth/permisos';

const CHIPS: { key: ChipPoliza; label: string }[] = [
  { key: 'todas', label: 'Todas' },
  { key: 'vigente', label: 'Vigentes' },
  { key: 'por_vencer', label: 'Por vencer' },
  { key: 'vencida', label: 'Vencidas' },
  { key: 'nueva', label: 'Nuevas' },
];

export default function PolizasListPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const puede = usePuede();
  const { search: escrita, setSearch } = useGlobalSearch();
  // HU-003 RN-1: 2 caracteres o más y 300 ms sin escribir.
  const search = useBusquedaAplicada(escrita);
  const [params, setParams] = useSearchParams();
  const filtros = leerListado(params);
  const [sel, setSel] = useState<Record<number, boolean>>({});

  /** Cambia los filtros en la URL (design D7). Salvo la página, todo cambio vuelve a la 1. */
  function cambiar(cambio: Partial<EstadoListado>) {
    const siguiente = { ...filtros, pagina: 1, ...cambio };
    setParams(escribirListado(siguiente), { replace: true });
  }

  // Una búsqueda nueva también vuelve a la primera página.
  const busquedaPrevia = useRef(search);
  useEffect(() => {
    if (busquedaPrevia.current === search) return;
    busquedaPrevia.current = search;
    if (filtros.pagina !== 1) cambiar({ pagina: 1 });
    // `cambiar` y `filtros` se recalculan en cada render; sólo interesa la búsqueda.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search]);

  const { datos, error, cargando, recargar } = useConsulta(
    (signal) =>
      listarPolizas(
        {
          q: search,
          estado: filtros.estado,
          aseguradora: filtros.aseguradora,
          ramo: filtros.ramo,
          pagina: filtros.pagina,
        },
        signal,
      ),
    [search, filtros.estado, filtros.aseguradora, filtros.ramo, filtros.pagina],
  );

  const filas = datos?.resultados ?? [];
  const conteos = datos?.conteos ?? { todas: 0, vigente: 0, por_vencer: 0, vencida: 0, nueva: 0 };
  const total = datos?.total ?? 0;
  const totalAgencia = datos?.total_agencia ?? 0;
  const paginas = datos?.paginas ?? 1;
  const paginaActual = datos?.pagina ?? 1;
  const hayFiltros = filtros.estado !== 'todas' || filtros.aseguradora !== null || filtros.ramo !== null;

  const statusChips = CHIPS.map((c) => ({
    key: c.key,
    label: c.label,
    count: conteos[c.key],
    testId: `chip-${c.key}`,
  }));

  const selCount = Object.values(sel).filter(Boolean).length;
  const allChecked = filas.length > 0 && filas.every((p) => sel[p.id]);

  function abrir(p: PolizaFila) {
    // HU-013 CA-6: el detalle vuelve al listado con los mismos filtros.
    navigate(`/polizas/${p.id}`, { state: { desde: location.search } });
  }
  function toggleRow(id: number) {
    setSel((s) => ({ ...s, [id]: !s[id] }));
  }
  function toggleAll(checked: boolean) {
    if (!checked) return setSel({});
    const next: Record<number, boolean> = {};
    filas.forEach((p) => (next[p.id] = true));
    setSel(next);
  }
  function limpiarFiltros() {
    cambiar({ estado: 'todas', aseguradora: null, ramo: null });
  }

  return (
    <>
      <div className="pagehd">
        <div>
          <h1 className="h1">Listado de pólizas</h1>
          <p className="psub" data-testid="polizas-conteo">
            {total} de {totalAgencia} pólizas · {selCount} seleccionadas
          </p>
        </div>
        {puede('polizas.crear') && (
          <Link to="/polizas/nueva" className="btn btn-pri" data-testid="btn-crear-poliza">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
              <path d="M12 5v14M5 12h14" />
            </svg>
            Crear póliza
          </Link>
        )}
      </div>

      <div className="tabs">
        <div className="tab on">Pólizas<span className="tab-ct">{totalAgencia}</span></div>
        <div className="tab">Anexos</div>
        <div className="tab">Vinculados</div>
      </div>

      <div className="toolbar">
        <Chips chips={statusChips} active={filtros.estado} onChange={(k) => cambiar({ estado: k as ChipPoliza })} />
        <div style={{ flex: 1 }} />
        <div className="selctl">
          <select
            className="sel"
            aria-label="Filtrar por aseguradora"
            data-testid="poliza-filtro-aseguradora"
            value={filtros.aseguradora ?? ''}
            onChange={(e) => cambiar({ aseguradora: e.target.value ? Number(e.target.value) : null })}
          >
            <option value="">Todas las aseguradoras</option>
            {(datos?.aseguradoras ?? []).map((a) => (
              <option key={a.id} value={a.id}>{a.nombre}</option>
            ))}
          </select>
          <select
            className="sel"
            aria-label="Filtrar por ramo"
            data-testid="poliza-filtro-ramo"
            value={filtros.ramo ?? ''}
            onChange={(e) => cambiar({ ramo: e.target.value ? Number(e.target.value) : null })}
          >
            <option value="">Todos los ramos</option>
            {(datos?.ramos ?? []).map((r) => (
              <option key={r.id} value={r.id}>{r.nombre}</option>
            ))}
          </select>
          <div className="seg">
            <button
              className={filtros.vista === 'tabla' ? 'on' : ''}
              onClick={() => cambiar({ vista: 'tabla', pagina: filtros.pagina })}
              type="button"
              data-testid="vista-tabla"
              aria-pressed={filtros.vista === 'tabla'}
            >
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M3 6h18M3 12h18M3 18h18" />
              </svg>
              Tabla
            </button>
            <button
              className={filtros.vista === 'tarjetas' ? 'on' : ''}
              onClick={() => cambiar({ vista: 'tarjetas', pagina: filtros.pagina })}
              type="button"
              data-testid="vista-tarjetas"
              aria-pressed={filtros.vista === 'tarjetas'}
            >
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <rect x="3" y="3" width="7" height="7" rx="1.5" />
                <rect x="14" y="3" width="7" height="7" rx="1.5" />
                <rect x="3" y="14" width="7" height="7" rx="1.5" />
                <rect x="14" y="14" width="7" height="7" rx="1.5" />
              </svg>
              Tarjetas
            </button>
          </div>
        </div>
      </div>

      {selCount > 0 && (
        <div className="bulkbar">
          <span className="bulk-n">{selCount} seleccionadas</span>
          <div className="bulk-sp" />
          <button className="bulkbtn" onClick={() => setSel({})} type="button">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
              <path d="M18 6L6 18M6 6l12 12" />
            </svg>
            Limpiar
          </button>
        </div>
      )}

      {error !== null ? (
        <div className="card empty" data-testid="polizas-error">
          {error.message}
          <div style={{ marginTop: 12 }}>
            <button className="btn btn-sm" type="button" onClick={recargar}>
              Reintentar
            </button>
          </div>
        </div>
      ) : datos === null && cargando ? (
        <div className="card empty">Cargando pólizas…</div>
      ) : filas.length === 0 ? (
        <div className="card empty" data-testid="polizas-vacio">
          {search !== ''
            ? `Ninguna póliza coincide con "${search}"`
            : hayFiltros
              ? 'Ninguna póliza cumple los filtros'
              : 'No hay pólizas para mostrar'}
          {(search !== '' || hayFiltros) && (
            <div style={{ marginTop: 12, display: 'flex', gap: 8, justifyContent: 'center' }}>
              {search !== '' && (
                <button className="btn btn-sm" type="button" onClick={() => setSearch('')} data-testid="btn-limpiar-busqueda">
                  Limpiar búsqueda
                </button>
              )}
              {hayFiltros && (
                <button className="btn btn-sm" type="button" onClick={limpiarFiltros} data-testid="btn-limpiar-filtros">
                  Limpiar filtros
                </button>
              )}
            </div>
          )}
        </div>
      ) : (
        <>
          {filtros.vista === 'tabla' ? (
            <div className="card tblwrap">
              <table className="tbl">
                <thead>
                  <tr>
                    <th style={{ width: 38 }}>
                      <input
                        type="checkbox"
                        className="ck"
                        aria-label="Seleccionar todas"
                        checked={allChecked}
                        onChange={(e) => toggleAll(e.target.checked)}
                      />
                    </th>
                    <th>Nº de póliza</th>
                    <th>Cliente</th>
                    <th>Aseguradora</th>
                    <th>Ramo</th>
                    <th>Prima anual</th>
                    <th>Vigencia</th>
                    <th>Estado</th>
                    <th style={{ width: 50 }} />
                  </tr>
                </thead>
                <tbody>
                  {filas.map((p) => (
                    <tr
                      key={p.id}
                      className={`prow${sel[p.id] ? ' sel' : ''}`}
                      onClick={() => abrir(p)}
                      data-testid="poliza-fila"
                    >
                      <td onClick={(e) => e.stopPropagation()}>
                        <input
                          type="checkbox"
                          className="ck"
                          aria-label={`Seleccionar ${p.numero}`}
                          data-testid="poliza-casilla"
                          checked={!!sel[p.id]}
                          onChange={() => toggleRow(p.id)}
                        />
                      </td>
                      <td>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                          <span className="pnum mono" data-testid="poliza-numero">{p.numero}</span>
                          {p.nueva && <span className="tag-new" data-testid="poliza-tag-nueva">NUEVA</span>}
                          {p.renovacion && <span className="tag-ren" data-testid="poliza-tag-renov">RENOV</span>}
                        </div>
                        <div className="cli-doc">{p.riesgo}</div>
                      </td>
                      <td>
                        <div className="cli-nm" data-testid="poliza-cliente">{p.cliente}</div>
                        <div className="cli-doc mono">{p.documento}</div>
                      </td>
                      <td data-testid="poliza-aseguradora">{p.aseguradora}</td>
                      <td data-testid="poliza-ramo">{p.ramo}</td>
                      <td className="money">{fmt(Number(p.prima_total))}</td>
                      <td className="vig">
                        <div className="vig-dates">{fechaDeDia(p.fecha_inicio)} → {fechaDeDia(p.fecha_fin)}</div>
                        <div
                          className="bar"
                          role="progressbar"
                          aria-label={`Avance de la vigencia de ${p.numero}`}
                          aria-valuenow={p.avance}
                          aria-valuemin={0}
                          aria-valuemax={100}
                          data-testid="poliza-avance"
                        >
                          <i style={{ width: `${p.avance}%`, background: colorDeVigencia(p.estado_vigencia) }} />
                        </div>
                        <div className="vig-left" data-testid="poliza-dias">{p.etiqueta_dias}</div>
                      </td>
                      <td>
                        <span className={`badge ${claseDeVigencia(p.estado_vigencia)}`} data-testid="poliza-estado">
                          <span className="b-dot" />{p.estado_vigencia}
                        </span>
                      </td>
                      <td onClick={(e) => e.stopPropagation()}>
                        <div className="rowact">
                          <button
                            className="actbtn"
                            onClick={() => abrir(p)}
                            type="button"
                            aria-label={`Ver la póliza ${p.numero}`}
                          >
                            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                              <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                              <circle cx="12" cy="12" r="3" />
                            </svg>
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="cards-grid">
              {filas.map((p) => (
                <div className="card pcard" key={p.id} onClick={() => abrir(p)} data-testid="poliza-tarjeta">
                  <div className="pcard-hd">
                    <div>
                      <div className="pcard-num mono" data-testid="poliza-numero">{p.numero}</div>
                      <div className="pcard-cli" data-testid="poliza-cliente">{p.cliente}</div>
                    </div>
                    <span className={`badge ${claseDeVigencia(p.estado_vigencia)}`} data-testid="poliza-estado">
                      <span className="b-dot" />{p.estado_vigencia}
                    </span>
                  </div>
                  <div className="pcard-grid">
                    <div>
                      <div className="mini-l">Aseguradora</div>
                      <div className="mini-v" data-testid="poliza-aseguradora">{p.aseguradora}</div>
                    </div>
                    <div>
                      <div className="mini-l">Ramo</div>
                      <div className="mini-v" data-testid="poliza-ramo">{p.ramo}</div>
                    </div>
                    <div>
                      <div className="mini-l">Prima anual</div>
                      <div className="mini-v money" data-testid="poliza-prima">{fmt(Number(p.prima_total))}</div>
                    </div>
                    <div>
                      <div className="mini-l">Vence</div>
                      <div className="mini-v" data-testid="poliza-vence">{fechaDeDia(p.fecha_fin)}</div>
                    </div>
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                    <span className="cli-doc" data-testid="poliza-dias">{p.etiqueta_dias}</span>
                    <span style={{ fontSize: 12.5, fontWeight: 600, color: 'var(--brand)' }}>Abrir →</span>
                  </div>
                </div>
              ))}
            </div>
          )}

          <div className="pager">
            <span>Mostrando {filas.length} de {total} pólizas</span>
            <div className="pg-btns">
              <button
                className="pgb"
                type="button"
                aria-label="Página anterior"
                disabled={paginaActual <= 1}
                onClick={() => cambiar({ pagina: paginaActual - 1 })}
              >
                ‹
              </button>
              {paginasVisibles(paginaActual, paginas).map((n) => (
                <button
                  key={n}
                  className={`pgb${n === paginaActual ? ' on' : ''}`}
                  type="button"
                  onClick={() => cambiar({ pagina: n })}
                >
                  {n}
                </button>
              ))}
              <button
                className="pgb"
                type="button"
                aria-label="Página siguiente"
                data-testid="polizas-pagina-siguiente"
                disabled={paginaActual >= paginas}
                onClick={() => cambiar({ pagina: paginaActual + 1 })}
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
