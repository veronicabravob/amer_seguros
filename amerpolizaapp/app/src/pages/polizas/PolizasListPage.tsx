import { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { paginasVisibles } from '../../api/clientes';
import { listaLegible } from '../../api/documentos';
import {
  claseDeVigencia,
  claveListado,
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
import FiltroMultiple from '../../components/filtros/FiltroMultiple';
import LimpiarFiltros from '../../components/filtros/LimpiarFiltros';
import { alternarChip, comoOpciones, contarActivos, enConsulta, todos } from '../../components/filtros/seleccion';
import Chips from '../../components/ui/Chips';
import { usePuede } from '../../components/auth/permisos';
import type { Accion } from '../../api/sesion';
import { POLIZAS, textoSeleccion } from '../../data/seleccion';
import BarraAcciones from '../../components/seleccion/BarraAcciones';
import DialogoExportar from '../../components/seleccion/DialogoExportar';
import { AvisoSeleccion, ConfirmarLote, ResultadoLoteModal } from '../../components/seleccion/DialogosLote';
import {
  useAvisoSeleccion,
  useLote,
  useSeleccion,
  type AccionDeLote,
} from '../../components/seleccion/useSeleccion';

/**
 * Acciones por lote de la barra (HU-024 D6): cada una exige su permiso de la matriz y se
 * registra en el backend (`apps/core/lotes.py`). Punto de extensión: "Renovar" (HU-016, E6).
 */
const ACCIONES_POLIZAS: (AccionDeLote & { permiso: Accion })[] = [
  {
    // HU-026 (design D8): el aviso de vencimiento por correo, a pedido del asesor.
    clave: 'enviar_aviso',
    etiqueta: 'Enviar aviso de vencimiento',
    permiso: 'notificaciones.enviar',
    descripcion:
      'Se enviará por correo al tomador de cada póliza. No lo reciben los clientes sin autorización de datos, con el aviso desactivado o sin correo.',
  },
];

const CHIPS: { key: ChipPoliza; label: string }[] = [
  { key: 'todas', label: 'Todas' },
  { key: 'vigente', label: 'Vigentes' },
  { key: 'por_vencer', label: 'Por vencer' },
  { key: 'vencida', label: 'Vencidas' },
  // HU-064: vencidas que no se iban a renovar.
  { key: 'no_renovable', label: 'No renovables' },
  { key: 'nueva', label: 'Nuevas' },
  // HU-045: las pólizas con estado Cancelada.
  { key: 'cancelada', label: 'Canceladas' },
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

  /** Cambia los filtros en la URL (design D7). Salvo la página, todo cambio vuelve a la 1. */
  function cambiar(cambio: Partial<EstadoListado>) {
    const siguiente = { ...filtros, pagina: 1, ...cambio };
    setParams(escribirListado(siguiente), { replace: true });
  }

  const { datos, error, cargando, recargar } = useConsulta(
    (signal) =>
      listarPolizas(
        {
          q: search,
          estado: filtros.estado,
          aseguradora: filtros.aseguradora,
          ramo: filtros.ramo,
          documentos: filtros.documentos,
          pagina: filtros.pagina,
        },
        signal,
      ),
    [search, claveListado(filtros)],
  );

  const filas = datos?.resultados ?? [];
  const seleccion = useSeleccion(filas.map((p) => p.id));
  const aviso = useAvisoSeleccion(seleccion.cantidad, seleccion.limpiar);
  const lote = useLote('polizas', () => {
    seleccion.limpiar();
    recargar();
  });
  const acciones = ACCIONES_POLIZAS.filter((a) => puede(a.permiso));
  // HU-025: exportar lo filtrado (barra de herramientas) o lo seleccionado (barra de acciones).
  const [exportando, setExportando] = useState<'filtro' | 'seleccion' | null>(null);
  // D2: la búsqueda global no puede detenerse; si limpia la selección se avisa.
  const [seleccionLimpiada, setSeleccionLimpiada] = useState(false);

  /** RN-1: un cambio de filtro o de página con selección pide confirmación antes. */
  function cambiarFiltro(cambio: Partial<EstadoListado>) {
    aviso.proteger(() => cambiar(cambio));
  }

  // Una búsqueda nueva también vuelve a la primera página y vacía la selección (D2).
  const busquedaPrevia = useRef(search);
  useEffect(() => {
    if (busquedaPrevia.current === search) return;
    busquedaPrevia.current = search;
    if (seleccion.cantidad > 0) {
      seleccion.limpiar();
      setSeleccionLimpiada(true);
    }
    if (filtros.pagina !== 1) cambiar({ pagina: 1 });
    // `cambiar`, `filtros` y `seleccion` se recalculan en cada render; sólo interesa la búsqueda.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search]);
  const conteos = datos?.conteos ?? { todas: 0, vigente: 0, por_vencer: 0, vencida: 0, no_renovable: 0, nueva: 0, cancelada: 0 };
  const total = datos?.total ?? 0;
  const totalAgencia = datos?.total_agencia ?? 0;
  const paginas = datos?.paginas ?? 1;
  const paginaActual = datos?.pagina ?? 1;
  // HU-047: cada filtro activo cuenta una vez (los chips de estado, juntos, cuentan como uno).
  const activos =
    contarActivos(filtros.aseguradora, filtros.ramo) +
    (filtros.estado.length > 0 ? 1 : 0) +
    (filtros.documentos !== null ? 1 : 0);
  const hayFiltros = activos > 0;

  const statusChips = CHIPS.map((c) => ({
    key: c.key,
    label: c.label,
    count: conteos[c.key],
    testId: `chip-${c.key}`,
  }));

  function abrir(p: PolizaFila) {
    // HU-013 CA-6: el detalle vuelve al listado con los mismos filtros.
    navigate(`/polizas/${p.id}`, { state: { desde: location.search } });
  }
  function toggleRow(id: number) {
    setSeleccionLimpiada(false);
    seleccion.alternar(id);
  }
  function toggleAll(checked: boolean) {
    setSeleccionLimpiada(false);
    seleccion.marcarPagina(checked);
  }
  function limpiarFiltros() {
    cambiarFiltro({ estado: [], aseguradora: todos(), ramo: todos(), documentos: null });
  }
  const numeroDe = (id: number) => filas.find((p) => p.id === id)?.numero;

  return (
    <>
      <div className="pagehd">
        <div>
          <h1 className="h1">Listado de pólizas</h1>
          <p className="psub" data-testid="polizas-conteo">
            {total} de {totalAgencia} pólizas · {textoSeleccion(seleccion.cantidad, POLIZAS)}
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
        <Chips
          label="Estado de la póliza"
          todos="todas"
          chips={statusChips}
          active={filtros.estado}
          onChange={(k) => cambiarFiltro({ estado: alternarChip(filtros.estado, k, 'todas') })}
        />
        <div style={{ flex: 1 }} />
        <div className="selctl">
          <FiltroMultiple
            etiqueta="Aseguradora"
            todos="Todas las aseguradoras"
            plural="aseguradoras"
            opciones={comoOpciones(datos?.aseguradoras ?? [])}
            valor={filtros.aseguradora}
            onChange={(a) => cambiarFiltro({ aseguradora: a })}
            testId="poliza-filtro-aseguradora"
          />
          <FiltroMultiple
            etiqueta="Ramo"
            todos="Todos los ramos"
            plural="ramos"
            opciones={comoOpciones(datos?.ramos ?? [])}
            valor={filtros.ramo}
            onChange={(r) => cambiarFiltro({ ramo: r })}
            testId="poliza-filtro-ramo"
          />
          {/* HU-032 D6: pólizas a las que les falta un documento obligatorio de su línea. */}
          <select
            className="sel"
            aria-label="Filtrar por documentos"
            data-testid="poliza-filtro-documentos"
            value={filtros.documentos ?? ''}
            onChange={(e) => cambiarFiltro({ documentos: e.target.value === 'pendientes' ? 'pendientes' : null })}
          >
            <option value="">Todos los documentos</option>
            <option value="pendientes">Documentos pendientes</option>
          </select>
          <button
            className="btn"
            type="button"
            onClick={() => setExportando('filtro')}
            disabled={datos === null}
            data-testid="btn-exportar"
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8M16 6l-4-4-4 4M12 2v13" />
            </svg>
            Exportar
          </button>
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
        <LimpiarFiltros activos={activos} onLimpiar={limpiarFiltros} />
      </div>

      <BarraAcciones
        cantidad={seleccion.cantidad}
        todas={seleccion.todas}
        sustantivo={POLIZAS}
        onLimpiar={seleccion.limpiar}
      >
        <button className="bulkbtn" type="button" data-testid="bulk-accion-exportar" onClick={() => setExportando('seleccion')}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8M16 6l-4-4-4 4M12 2v13" />
          </svg>
          Exportar
        </button>
        {acciones.map((a) => (
          <button
            key={a.clave}
            className="bulkbtn"
            type="button"
            data-testid={`bulk-accion-${a.clave}`}
            onClick={() => lote.pedirConfirmacion(a, seleccion.ids())}
          >
            {a.etiqueta}
          </button>
        ))}
      </BarraAcciones>
      {seleccionLimpiada && seleccion.cantidad === 0 && (
        <div className="hint" style={{ marginBottom: 10 }} data-testid="aviso-seleccion-limpiada">
          Se limpió la selección porque cambió la búsqueda.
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
              <table className="tbl tbl-pol">
                <thead>
                  <tr>
                    <th style={{ width: 38 }}>
                      <input
                        type="checkbox"
                        className="ck"
                        aria-label="Seleccionar todas"
                        data-testid="sel-todas"
                        checked={seleccion.todas}
                        onChange={(e) => toggleAll(e.target.checked)}
                      />
                    </th>
                    <th>Nº de póliza</th>
                    <th>Cliente</th>
                    <th>Aseguradora</th>
                    <th>Ramo</th>
                    <th>Prima anual</th>
                    <th>Vigencia</th>
                    <th>Estado de la póliza</th>
                    <th style={{ width: 50 }} />
                  </tr>
                </thead>
                <tbody>
                  {filas.map((p) => (
                    <tr
                      key={p.id}
                      className={`prow${seleccion.marcada(p.id) ? ' sel' : ''}`}
                      onClick={() => abrir(p)}
                      data-testid="poliza-fila"
                    >
                      <td onClick={(e) => e.stopPropagation()}>
                        <input
                          type="checkbox"
                          className="ck"
                          aria-label={`Seleccionar ${p.numero}`}
                          data-testid="poliza-casilla"
                          checked={seleccion.marcada(p.id)}
                          onChange={() => toggleRow(p.id)}
                        />
                      </td>
                      <td>
                        <div className="pnum-row">
                          <span className="pnum mono" data-testid="poliza-numero">{p.numero}</span>
                          {p.nueva && <span className="tag-new" data-testid="poliza-tag-nueva">NUEVA</span>}
                          {p.renovacion && <span className="tag-ren" data-testid="poliza-tag-renov">RENOV</span>}
                          <EtiquetaDocumentos poliza={p} />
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
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                        <div className="pcard-num mono" data-testid="poliza-numero">{p.numero}</div>
                        <EtiquetaDocumentos poliza={p} />
                      </div>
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
                onClick={() => cambiarFiltro({ pagina: paginaActual - 1 })}
              >
                ‹
              </button>
              {paginasVisibles(paginaActual, paginas).map((n) => (
                <button
                  key={n}
                  className={`pgb${n === paginaActual ? ' on' : ''}`}
                  type="button"
                  onClick={() => cambiarFiltro({ pagina: n })}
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
                onClick={() => cambiarFiltro({ pagina: paginaActual + 1 })}
              >
                ›
              </button>
            </div>
          </div>
        </>
      )}

      {aviso.abierto && (
        <AvisoSeleccion
          cantidad={seleccion.cantidad}
          sustantivo={POLIZAS}
          onSeguir={aviso.seguir}
          onConservar={aviso.conservar}
        />
      )}
      {lote.accion !== null && (
        <ConfirmarLote
          accion={lote.accion}
          cantidad={lote.cantidad}
          sustantivo={POLIZAS}
          enviando={lote.enviando}
          error={lote.error}
          onConfirmar={lote.confirmar}
          onCancelar={lote.cancelar}
        />
      )}
      {exportando !== null && (
        <DialogoExportar
          modulo="polizas"
          sustantivo={POLIZAS}
          cantidad={exportando === 'seleccion' ? seleccion.cantidad : total}
          ids={exportando === 'seleccion' ? seleccion.ids() : undefined}
          filtros={{
            q: search,
            // HU-047: los mismos filtros múltiples del listado.
            estado: filtros.estado,
            ...enConsulta('aseguradora', filtros.aseguradora),
            ...enConsulta('ramo', filtros.ramo),
            documentos: filtros.documentos,
          }}
          conRango
          onCerrar={() => setExportando(null)}
        />
      )}
      {lote.resultado !== null && (
        <ResultadoLoteModal
          resultado={lote.resultado}
          sustantivo={POLIZAS}
          nombreDe={numeroDe}
          onCerrar={lote.cerrarResultado}
        />
      )}
    </>
  );
}

/** HU-032 D6: marca de la fila cuando a la póliza le faltan documentos obligatorios. */
function EtiquetaDocumentos({ poliza }: { poliza: PolizaFila }) {
  const pendientes = poliza.documentos_pendientes ?? [];
  if (pendientes.length === 0) return null;
  const texto = `Documentos pendientes: ${listaLegible(pendientes)}`;
  return (
    <span className="tag-doc" title={texto} aria-label={texto} data-testid="poliza-tag-documentos">
      DOCS
    </span>
  );
}
