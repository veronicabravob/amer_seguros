/**
 * HU-033 — Cobros → Por cobrar: las cuotas con saldo de todas las pólizas no canceladas.
 *
 * Estructura de listado (`.pagehd` → `.tabs` → `.toolbar` → `.card` → `.pager`), filtros en la URL
 * como el listado de pólizas (HU-012 D7) y tabla compacta sin desplazamiento horizontal desde
 * 1280 px. Las pestañas de las HU siguientes son marcadores sin acción.
 */

import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { paginasVisibles } from '../../api/clientes';
import {
  escribirPorCobrar,
  leerPorCobrar,
  listarPorCobrar,
  textoDeMora,
  type ChipPorCobrar,
  type CuotaPorCobrar,
  type EstadoPorCobrar,
} from '../../api/cobros';
import { claseDeEstadoCuota } from '../../api/expediente';
import { fechaDeDia } from '../../api/polizas';
import { useConsulta } from '../../api/useConsulta';
import Chips from '../../components/ui/Chips';
import StatusBadge from '../../components/ui/StatusBadge';
import { useBusquedaAplicada } from '../../context/useBusquedaAplicada';
import { pesos } from '../../data/helpers';

const CHIPS: { key: ChipPorCobrar; label: string }[] = [
  { key: 'todas', label: 'Todas' },
  { key: 'vencida', label: 'Vencidas' },
  { key: 'parcial', label: 'Parciales' },
  { key: 'pendiente', label: 'Pendientes' },
];

/** Pestañas del módulo: sólo Por cobrar existe en HU-033 (las demás llegan con HU-034 a 036). */
const PROXIMAS = ['Recibos y caja', 'Por pagar a aseguradoras', 'Comisiones por cobrar'];

export default function PorCobrarPage() {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const filtros = leerPorCobrar(params);
  const [texto, setTexto] = useState(filtros.q);
  // HU-003 RN-1: 2 caracteres o más y 300 ms sin escribir.
  const q = useBusquedaAplicada(texto);

  function cambiar(cambio: Partial<EstadoPorCobrar>) {
    setParams(escribirPorCobrar({ ...filtros, pagina: 1, ...cambio }), { replace: true });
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
    (signal) => listarPorCobrar(filtros, signal),
    [filtros.q, filtros.estado, filtros.aseguradora, filtros.vendedor, filtros.desde, filtros.hasta, filtros.pagina],
  );

  const filas = datos?.resultados ?? [];
  const conteos = datos?.conteos ?? { todas: 0, vencida: 0, parcial: 0, pendiente: 0 };
  const total = datos?.total ?? 0;
  const paginaActual = datos?.pagina ?? 1;
  const paginas = datos?.paginas ?? 1;
  const hayFiltros =
    filtros.q !== '' ||
    filtros.estado !== 'todas' ||
    filtros.aseguradora !== null ||
    filtros.vendedor !== null ||
    filtros.desde !== '' ||
    filtros.hasta !== '';

  function abrir(c: CuotaPorCobrar) {
    navigate(`/polizas/${c.poliza_id}?tab=cobros`);
  }

  function limpiar() {
    setTexto('');
    busquedaPrevia.current = '';
    setParams(new URLSearchParams(), { replace: true });
  }

  return (
    <>
      <div className="pagehd">
        <div>
          <h1 className="h1">Cobros</h1>
          <p className="psub" data-testid="por-cobrar-resumen">
            {total} {total === 1 ? 'cuota' : 'cuotas'} por cobrar · saldo{' '}
            <b className="money" data-testid="por-cobrar-saldo">{pesos(datos?.totales.saldo)}</b> · vencido{' '}
            <b className="money" data-testid="por-cobrar-vencido">{pesos(datos?.totales.vencido)}</b>
          </p>
        </div>
      </div>

      <div className="tabs">
        <div className="tab on" data-testid="tab-por-cobrar">
          Por cobrar<span className="tab-ct">{conteos.todas}</span>
        </div>
        {PROXIMAS.map((nombre) => (
          <div key={nombre} className="tab" aria-disabled="true" title="Disponible en una próxima entrega">
            {nombre}
          </div>
        ))}
      </div>

      <div className="toolbar">
        <div className="tb-search" style={{ maxWidth: 260 }}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="11" cy="11" r="8" />
            <path d="M21 21l-4-4" />
          </svg>
          <input
            placeholder="Buscar póliza, cliente, documento…"
            aria-label="Buscar por póliza, cliente o documento"
            data-testid="por-cobrar-buscador"
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
          />
        </div>
        <Chips
          chips={CHIPS.map((c) => ({ key: c.key, label: c.label, count: conteos[c.key], testId: `chip-cobro-${c.key}` }))}
          active={filtros.estado}
          onChange={(k) => cambiar({ estado: k as ChipPorCobrar })}
        />
        <div style={{ flex: 1 }} />
        <div className="selctl">
          <select
            className="sel"
            aria-label="Filtrar por aseguradora"
            data-testid="por-cobrar-filtro-aseguradora"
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
            aria-label="Filtrar por vendedor"
            data-testid="por-cobrar-filtro-vendedor"
            value={filtros.vendedor ?? ''}
            onChange={(e) => cambiar({ vendedor: e.target.value ? Number(e.target.value) : null })}
          >
            <option value="">Todos los vendedores</option>
            {(datos?.vendedores ?? []).map((v) => (
              <option key={v.id} value={v.id}>{v.nombre}</option>
            ))}
          </select>
          <input
            className="sel-fecha"
            type="date"
            aria-label="Vencimiento desde"
            title="Vencimiento desde"
            data-testid="por-cobrar-desde"
            value={filtros.desde}
            onChange={(e) => cambiar({ desde: e.target.value })}
          />
          <input
            className="sel-fecha"
            type="date"
            aria-label="Vencimiento hasta"
            title="Vencimiento hasta"
            data-testid="por-cobrar-hasta"
            value={filtros.hasta}
            onChange={(e) => cambiar({ hasta: e.target.value })}
          />
        </div>
      </div>

      {error !== null ? (
        <div className="card empty" data-testid="por-cobrar-error">
          {error.message}
          <div style={{ marginTop: 12 }}>
            <button className="btn btn-sm" type="button" onClick={recargar}>Reintentar</button>
          </div>
        </div>
      ) : datos === null && cargando ? (
        <div className="card empty">Cargando cuotas por cobrar…</div>
      ) : filas.length === 0 ? (
        <div className="card empty" data-testid="por-cobrar-vacio">
          {hayFiltros ? 'Ninguna cuota cumple los filtros' : 'No hay cuotas por cobrar'}
          {hayFiltros && (
            <div style={{ marginTop: 12 }}>
              <button className="btn btn-sm" type="button" onClick={limpiar} data-testid="btn-limpiar-filtros-cobro">
                Limpiar filtros
              </button>
            </div>
          )}
        </div>
      ) : (
        <>
          <div className="card tblwrap">
            <table className="tbl tbl-pol tbl-cob">
              <thead>
                <tr>
                  <th>Cuota</th>
                  <th>Póliza</th>
                  <th>Cliente</th>
                  <th>Aseguradora</th>
                  <th>Vence</th>
                  <th>Valor</th>
                  <th>Saldo</th>
                  <th>Estado</th>
                  <th>Mora</th>
                </tr>
              </thead>
              <tbody>
                {filas.map((c) => (
                  <tr key={c.id} className="prow" onClick={() => abrir(c)} data-testid="cobro-fila">
                    <td className="mono" data-testid="cobro-cuota">{c.etiqueta}</td>
                    <td>
                      <Link
                        to={`/polizas/${c.poliza_id}?tab=cobros`}
                        className="pnum mono"
                        onClick={(e) => e.stopPropagation()}
                        aria-label={`Abrir la cartera de la póliza ${c.poliza_numero}`}
                        data-testid="cobro-poliza"
                      >
                        {c.poliza_numero}
                      </Link>
                      <div className="cli-doc">{c.ramo}</div>
                    </td>
                    <td>
                      <div className="cli-nm" data-testid="cobro-cliente">{c.cliente}</div>
                      <div className="cli-doc mono">{c.documento}</div>
                    </td>
                    <td data-testid="cobro-aseguradora">{c.aseguradora}</td>
                    <td className="nowrap" data-testid="cobro-vence">{fechaDeDia(c.fecha_vencimiento)}</td>
                    <td className="money">{pesos(c.valor)}</td>
                    <td className="money" data-testid="cobro-saldo">{pesos(c.saldo)}</td>
                    <td data-testid="cobro-estado">
                      <StatusBadge label={c.estado} cls={claseDeEstadoCuota(c.estado)} />
                    </td>
                    <td className="nowrap" data-testid="cobro-mora">{textoDeMora(c.dias_mora)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="pager">
            <span>Mostrando {filas.length} de {total} cuotas</span>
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
                data-testid="por-cobrar-pagina-siguiente"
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
