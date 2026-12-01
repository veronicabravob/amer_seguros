/**
 * HU-034 — Cobros → Recibos y caja.
 *
 * Con `caja.cuadrar`: la caja en curso de una sede (totales por medio, efectivo esperado,
 * anulaciones pendientes y «Cerrar caja») junto a los últimos cuadres cerrados (`.det-grid`).
 * Para todos los que ven Cobros: el listado de recibos con buscador, chips, sede y fechas en la URL
 * (como Por cobrar), tabla `.tbl` sin desplazamiento horizontal desde 1280 px y `.pager`.
 */

import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { paginasVisibles } from '../../api/clientes';
import { erroresDe, montoDeEntrada, SIN_ERRORES, type ErroresFormulario } from '../../api/expediente';
import { fechaDeDia } from '../../api/polizas';
import {
  cerrarCaja,
  claseDeRecibo,
  claveRecibos,
  diferenciaDe,
  escribirFiltrosRecibos,
  leerFiltrosRecibos,
  listarCuadres,
  listarRecibos,
  obtenerCaja,
  pesosConSigno,
  textoDiferencia,
  type Caja,
  type ChipRecibo,
  type FiltrosRecibos,
} from '../../api/recibos';
import { useConsulta } from '../../api/useConsulta';
import { usePuede } from '../../components/auth/permisos';
import FiltroMultiple from '../../components/filtros/FiltroMultiple';
import LimpiarFiltros from '../../components/filtros/LimpiarFiltros';
import { alternarChip, comoOpciones, contarActivos, todos } from '../../components/filtros/seleccion';
import Chips from '../../components/ui/Chips';
import Modal from '../../components/ui/Modal';
import StatusBadge from '../../components/ui/StatusBadge';
import { useBusquedaAplicada } from '../../context/useBusquedaAplicada';
import { pesos } from '../../data/helpers';
import { AvisoError, EncabezadoPestana, ErrorCampo, PieModal } from '../polizas/expediente/comun';
import CobrosTabs from './CobrosTabs';
import { LIMITE_BUSQUEDA } from '../../data/limites';

const CHIPS: { key: ChipRecibo; label: string }[] = [
  { key: 'todos', label: 'Todos' },
  { key: 'emitido', label: 'Emitidos' },
  { key: 'anulado', label: 'Anulados' },
];

export default function RecibosCajaPage() {
  const puedeCuadrar = usePuede()('caja.cuadrar');
  return (
    <>
      <div className="pagehd">
        <div>
          <h1 className="h1">Cobros</h1>
          <p className="psub">Recibos de caja de los pagos que recibe AMER y cuadre diario por sede</p>
        </div>
      </div>
      <CobrosTabs activa="recibos" />
      {puedeCuadrar && <CajaEnCurso />}
      <ListadoRecibos />
    </>
  );
}

function CajaEnCurso() {
  const navigate = useNavigate();
  const [sede, setSede] = useState<number | null>(null);
  const [cerrando, setCerrando] = useState(false);
  const caja = useConsulta((signal) => obtenerCaja(sede, signal), [sede]);
  const sedeActual = caja.datos?.sede_id ?? sede;
  const cuadres = useConsulta((signal) => listarCuadres(sedeActual, signal), [sedeActual], {
    activa: sedeActual !== null,
  });
  const c = caja.datos;

  if (caja.error !== null) {
    return <div className="card empty" style={{ marginBottom: 16 }}>{caja.error.message}</div>;
  }
  if (c === null) return <div className="card empty" style={{ marginBottom: 16 }}>Cargando caja…</div>;

  return (
    <div className="det-grid" style={{ marginBottom: 18 }}>
      <div className="card" data-testid="caja">
        <EncabezadoPestana
          titulo={
            <>
              Caja en curso · <span data-testid="caja-sede">{c.sede}</span>{' '}
              <StatusBadge label={c.estado} cls="st-vencer" />
            </>
          }
        >
          <select
            className="sel"
            aria-label="Sede de la caja"
            value={c.sede_id}
            onChange={(e) => setSede(Number(e.target.value))}
            data-testid="caja-sede-select"
          >
            {c.sedes.map((s) => <option key={s.id} value={s.id}>{s.nombre}</option>)}
          </select>
          <button
            className="btn btn-pri btn-sm"
            type="button"
            disabled={!c.puede_cerrar}
            onClick={() => setCerrando(true)}
            data-testid="btn-cerrar-caja"
          >
            Cerrar caja
          </button>
        </EncabezadoPestana>
        {c.cerrada_hoy_id !== null && (
          <p className="hint" style={{ padding: '10px 18px 0' }} data-testid="caja-cerrada-hoy">
            La caja de hoy ya se cerró (<Link to={`/cobros/cuadres/${c.cerrada_hoy_id}`}>ver cuadre</Link>); lo que se
            reciba queda para el cuadre siguiente.
          </p>
        )}
        {c.desde !== null && c.desde !== c.fecha && (
          <p className="hint" style={{ padding: '10px 18px 0' }}>Incluye recibos sin cuadrar desde el {fechaDeDia(c.desde)}.</p>
        )}
        {c.por_medio.length === 0 ? (
          <div className="empty" style={{ padding: 30 }} data-testid="caja-vacia">Sin recibos por cuadrar</div>
        ) : (
          <TablaPorMedio caja={c} />
        )}
        {c.anulaciones.length > 0 && (
          <div style={{ padding: '4px 18px 14px' }} data-testid="caja-anulaciones">
            <div className="hint" style={{ marginBottom: 6 }}>Anulaciones de cajas ya cerradas (se descuentan en este cuadre)</div>
            {c.anulaciones.map((a) => (
              <div key={a.id} className="kv" style={{ padding: '6px 0' }} data-testid="caja-anulacion">
                <span className="k">
                  <Link to={`/cobros/recibos/${a.id}`} className="mono">{a.numero}</Link> · {a.medio_texto} · {a.motivo_anulacion}
                </span>
                <span className="v money">{pesosConSigno(-Number(a.valor))}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="card side-card" data-testid="cuadres">
        <div className="sc-hd">Cuadres cerrados · {c.sede}</div>
        {(cuadres.datos?.resultados ?? []).length === 0 ? (
          <div className="empty" style={{ padding: 30 }}>Aún no hay cuadres</div>
        ) : (
          (cuadres.datos?.resultados ?? []).slice(0, 6).map((q) => (
            <Link key={q.id} to={`/cobros/cuadres/${q.id}`} className="kv" style={{ textDecoration: 'none', color: 'inherit' }} data-testid="cuadre-fila">
              <span className="k">{fechaDeDia(q.fecha)} · {pesos(q.total_neto)}</span>
              <span className="v money">{textoDiferencia(q.diferencia)} {Number(q.diferencia) !== 0 && pesosConSigno(q.diferencia)}</span>
            </Link>
          ))
        )}
      </div>

      {cerrando && (
        <ModalCierre
          caja={c}
          onCerrar={() => setCerrando(false)}
          onListo={(id) => navigate(`/cobros/cuadres/${id}`)}
        />
      )}
    </div>
  );
}

function TablaPorMedio({ caja: c }: { caja: Caja }) {
  return (
    <div className="tblwrap">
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
            <tr key={m.medio} data-testid="caja-medio">
              <td data-testid="caja-medio-nombre">{m.medio_texto}</td>
              <td>{m.recibos}</td>
              <td className="money">{pesos(m.recibido)}</td>
              <td className="money">{Number(m.anulado) === 0 ? '—' : pesosConSigno(-Number(m.anulado))}</td>
              <td className="money" data-testid="caja-medio-neto">{pesosConSigno(m.neto)}</td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <td style={{ fontWeight: 700 }}>Total</td>
            <td>{c.recibos.filter((r) => r.estado === 'emitido').length}</td>
            <td className="money" style={{ fontWeight: 700 }}>{pesos(c.total_recibido)}</td>
            <td className="money" style={{ fontWeight: 700 }}>{Number(c.total_anulado) === 0 ? '—' : pesosConSigno(-Number(c.total_anulado))}</td>
            <td className="money" style={{ fontWeight: 700 }} data-testid="caja-total-neto">{pesosConSigno(c.total_neto)}</td>
          </tr>
          <tr>
            <td colSpan={4} style={{ fontWeight: 700 }}>Efectivo esperado en caja</td>
            <td className="money" style={{ fontWeight: 700 }} data-testid="caja-efectivo-esperado">{pesosConSigno(c.efectivo_esperado)}</td>
          </tr>
        </tfoot>
      </table>
    </div>
  );
}

function ModalCierre({ caja: c, onCerrar, onListo }: { caja: Caja; onCerrar: () => void; onListo: (id: number) => void }) {
  const [contado, setContado] = useState('');
  const [observacion, setObservacion] = useState('');
  const [errores, setErrores] = useState<ErroresFormulario>(SIN_ERRORES);
  const [guardando, setGuardando] = useState(false);
  const diferencia = diferenciaDe(montoDeEntrada(contado), c.efectivo_esperado);

  async function guardar() {
    setGuardando(true);
    setErrores(SIN_ERRORES);
    try {
      const cuadre = await cerrarCaja({ sede_id: c.sede_id, efectivo_contado: montoDeEntrada(contado), observacion });
      onListo(cuadre.id);
    } catch (fallo) {
      setErrores(erroresDe(fallo));
      setGuardando(false);
    }
  }

  const e = errores.campos;
  return (
    <Modal title={`Cerrar caja · ${c.sede}`} onClose={onCerrar}>
      {errores.general !== null && <AvisoError mensaje={errores.general} testid="cierre-error" />}
      <div className="kv" style={{ padding: '8px 0' }}>
        <span className="k">Recibos por cuadrar</span>
        <span className="v">{c.recibos.length}</span>
      </div>
      <div className="kv" style={{ padding: '8px 0' }}>
        <span className="k">Total neto (todos los medios)</span>
        <span className="v money">{pesosConSigno(c.total_neto)}</span>
      </div>
      <div className="kv" style={{ padding: '8px 0', marginBottom: 12 }}>
        <span className="k">Efectivo esperado</span>
        <span className="v money" data-testid="cierre-esperado">{pesosConSigno(c.efectivo_esperado)}</span>
      </div>
      <div className="fgrid">
        <div className="field">
          <label className="lbl" htmlFor="cierre-contado">Efectivo contado <span className="req">*</span></label>
          <input
            id="cierre-contado"
            className="inp money"
            inputMode="decimal"
            value={contado}
            onChange={(ev) => setContado(ev.target.value)}
            aria-invalid={e.efectivo_contado !== undefined}
            aria-describedby={e.efectivo_contado !== undefined ? 'cierre-contado-error' : undefined}
            data-testid="cierre-contado"
          />
          <ErrorCampo id="cierre-contado" mensaje={e.efectivo_contado} />
        </div>
        <div className="field">
          <span className="lbl">Diferencia</span>
          <div className="money" style={{ paddingTop: 9 }} data-testid="cierre-diferencia">
            {diferencia === null ? '—' : `${textoDiferencia(diferencia)} · ${pesosConSigno(diferencia)}`}
          </div>
        </div>
        <div className="field full">
          <label className="lbl" htmlFor="cierre-observacion">
            Observación {diferencia !== null && diferencia !== 0 && <span className="req">*</span>}
          </label>
          <textarea
            id="cierre-observacion"
            className="inp"
            rows={2}
            maxLength={300}
            value={observacion}
            onChange={(ev) => setObservacion(ev.target.value)}
            aria-invalid={e.observacion !== undefined}
            aria-describedby={e.observacion !== undefined ? 'cierre-observacion-error' : undefined}
            data-testid="cierre-observacion"
          />
          <ErrorCampo id="cierre-observacion" mensaje={e.observacion} />
        </div>
      </div>
      <PieModal onCancelar={onCerrar} onGuardar={guardar} guardando={guardando} texto="Cerrar caja" testId="btn-confirmar-cierre" />
    </Modal>
  );
}

function ListadoRecibos() {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const filtros = leerFiltrosRecibos(params);
  const [texto, setTexto] = useState(filtros.q);
  const q = useBusquedaAplicada(texto);

  function cambiar(cambio: Partial<FiltrosRecibos>) {
    setParams(escribirFiltrosRecibos({ ...filtros, pagina: 1, ...cambio }), { replace: true });
  }

  const busquedaPrevia = useRef(q);
  useEffect(() => {
    if (busquedaPrevia.current === q) return;
    busquedaPrevia.current = q;
    cambiar({ q });
    // Sólo interesa la búsqueda aplicada; `cambiar` y `filtros` cambian en cada render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q]);

  const { datos, error, cargando, recargar } = useConsulta(
    (signal) => listarRecibos(filtros, signal),
    [claveRecibos(filtros)],
  );
  const filas = datos?.resultados ?? [];
  const conteos = datos?.conteos ?? { todos: 0, emitido: 0, anulado: 0 };
  const total = datos?.total ?? 0;
  const paginaActual = datos?.pagina ?? 1;
  const paginas = datos?.paginas ?? 1;
  // HU-047: chips de estado, sede y fechas cuentan como filtros activos.
  const activos =
    contarActivos(filtros.sede) + (filtros.estado.length > 0 ? 1 : 0) + (filtros.desde !== '' || filtros.hasta !== '' ? 1 : 0);
  const hayFiltros = filtros.q !== '' || activos > 0;

  function limpiar() {
    setTexto('');
    busquedaPrevia.current = '';
    setParams(new URLSearchParams(), { replace: true });
  }

  return (
    <>
      <div className="toolbar">
        <div className="tb-search" style={{ maxWidth: 260 }}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="11" cy="11" r="8" />
            <path d="M21 21l-4-4" />
          </svg>
          <input
            placeholder="Buscar recibo, cliente, póliza…"
            aria-label="Buscar por recibo, cliente, documento o póliza"
            maxLength={LIMITE_BUSQUEDA}
            data-testid="recibos-buscador"
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
          />
        </div>
        <Chips
          label="Estado del recibo"
          todos="todos"
          chips={CHIPS.map((c) => ({ key: c.key, label: c.label, count: conteos[c.key], testId: `chip-recibo-${c.key}` }))}
          active={filtros.estado}
          onChange={(k) => cambiar({ estado: alternarChip(filtros.estado, k, 'todos') })}
        />
        <div style={{ flex: 1 }} />
        <div className="selctl">
          <FiltroMultiple
            etiqueta="Sede"
            todos="Todas las sedes"
            plural="sedes"
            opciones={comoOpciones(datos?.sedes ?? [])}
            valor={filtros.sede}
            onChange={(s) => cambiar({ sede: s })}
            testId="recibos-filtro-sede"
          />
          <input className="sel-fecha" type="date" aria-label="Emitidos desde" title="Emitidos desde" data-testid="recibos-desde" value={filtros.desde} onChange={(e) => cambiar({ desde: e.target.value })} />
          <input className="sel-fecha" type="date" aria-label="Emitidos hasta" title="Emitidos hasta" data-testid="recibos-hasta" value={filtros.hasta} onChange={(e) => cambiar({ hasta: e.target.value })} />
        </div>
        <LimpiarFiltros activos={activos} onLimpiar={() => cambiar({ estado: [], sede: todos(), desde: '', hasta: '' })} />
      </div>

      {error !== null ? (
        <div className="card empty" data-testid="recibos-error">
          {error.message}
          <div style={{ marginTop: 12 }}>
            <button className="btn btn-sm" type="button" onClick={recargar}>Reintentar</button>
          </div>
        </div>
      ) : datos === null && cargando ? (
        <div className="card empty">Cargando recibos…</div>
      ) : filas.length === 0 ? (
        <div className="card empty" data-testid="recibos-vacio">
          {hayFiltros ? 'Ningún recibo cumple los filtros' : 'Aún no hay recibos de caja'}
          {hayFiltros && (
            <div style={{ marginTop: 12 }}>
              <button className="btn btn-sm" type="button" onClick={limpiar}>Limpiar filtros</button>
            </div>
          )}
        </div>
      ) : (
        <>
          <div className="card tblwrap">
            <table className="tbl tbl-pol tbl-cob">
              <thead>
                <tr>
                  <th>Recibo</th>
                  <th>Fecha</th>
                  <th>Cliente</th>
                  <th>Pólizas</th>
                  <th>Medio</th>
                  <th>Valor</th>
                  <th>Estado</th>
                  <th>Cuadre</th>
                </tr>
              </thead>
              <tbody>
                {filas.map((r) => (
                  <tr key={r.id} className="prow" onClick={() => navigate(`/cobros/recibos/${r.id}`)} data-testid="recibo-fila">
                    <td>
                      <Link to={`/cobros/recibos/${r.id}`} className="pnum mono" onClick={(e) => e.stopPropagation()} data-testid="recibo-numero">
                        {r.numero}
                      </Link>
                      <div className="cli-doc">{r.sede}</div>
                    </td>
                    <td className="nowrap">{fechaDeDia(r.fecha)}</td>
                    <td>
                      <div className="cli-nm" data-testid="recibo-cliente">{r.cliente}</div>
                      <div className="cli-doc mono">{r.documento}</div>
                    </td>
                    <td className="mono">{r.polizas.join(', ')}</td>
                    <td>{r.medio_texto}</td>
                    <td className="money" data-testid="recibo-valor">{r.estado === 'anulado' ? <s>{pesos(r.valor)}</s> : pesos(r.valor)}</td>
                    <td data-testid="recibo-estado"><StatusBadge label={r.estado_texto} cls={claseDeRecibo(r.estado)} /></td>
                    <td className="nowrap" data-testid="recibo-cuadre">{r.cuadre_fecha === null ? 'Por cuadrar' : fechaDeDia(r.cuadre_fecha)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="pager">
            <span>Mostrando {filas.length} de {total} recibos</span>
            <div className="pg-btns">
              <button className="pgb" type="button" aria-label="Página anterior" disabled={paginaActual <= 1} onClick={() => cambiar({ pagina: paginaActual - 1 })}>‹</button>
              {paginasVisibles(paginaActual, paginas).map((n) => (
                <button key={n} className={`pgb${n === paginaActual ? ' on' : ''}`} type="button" onClick={() => cambiar({ pagina: n })}>{n}</button>
              ))}
              <button className="pgb" type="button" aria-label="Página siguiente" disabled={paginaActual >= paginas} onClick={() => cambiar({ pagina: paginaActual + 1 })}>›</button>
            </div>
          </div>
        </>
      )}
    </>
  );
}
