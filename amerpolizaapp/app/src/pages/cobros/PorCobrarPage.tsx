/**
 * HU-033 — Cobros → Por cobrar: las cuotas con saldo de todas las pólizas no canceladas.
 *
 * Estructura de listado (`.pagehd` → `.tabs` → `.toolbar` → `.card` → `.pager`), filtros en la URL
 * como el listado de pólizas (HU-012 D7) y tabla compacta sin desplazamiento horizontal desde
 * 1280 px. Las pestañas viven en `CobrosTabs` (HU-034: Recibos y caja).
 */

import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { paginasVisibles } from '../../api/clientes';
import {
  clavePorCobrar,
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
import FiltroMultiple from '../../components/filtros/FiltroMultiple';
import LimpiarFiltros from '../../components/filtros/LimpiarFiltros';
import { alternarChip, comoOpciones, contarActivos, todos } from '../../components/filtros/seleccion';
import Chips from '../../components/ui/Chips';
import StatusBadge from '../../components/ui/StatusBadge';
import { useBusquedaAplicada } from '../../context/useBusquedaAplicada';
import { pesos } from '../../data/helpers';
import CobrosTabs from './CobrosTabs';
import { LIMITE_BUSQUEDA } from '../../data/limites';

const CHIPS: { key: ChipPorCobrar; label: string }[] = [
  { key: 'todas', label: 'Todas' },
  { key: 'vencida', label: 'Vencidas' },
  { key: 'parcial', label: 'Parciales' },
  { key: 'pendiente', label: 'Pendientes' },
];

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
    [clavePorCobrar(filtros)],
  );

  const filas = datos?.resultados ?? [];
  const conteos = datos?.conteos ?? { todas: 0, vencida: 0, parcial: 0, pendiente: 0 };
  const total = datos?.total ?? 0;
  const paginaActual = datos?.pagina ?? 1;
  const paginas = datos?.paginas ?? 1;
  // HU-047: cuántos filtros hay activos (cada chip de estado, la aseguradora, el vendedor y las fechas).
  const activos =
    contarActivos(filtros.aseguradora, filtros.vendedor) +
    (filtros.estado.length > 0 ? 1 : 0) +
    (filtros.desde !== '' || filtros.hasta !== '' ? 1 : 0);
  const hayFiltros = filtros.q !== '' || activos > 0;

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

      <CobrosTabs activa="por-cobrar" conteo={conteos.todas} />

      <div className="toolbar">
        <div className="tb-search" style={{ maxWidth: 260 }}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="11" cy="11" r="8" />
            <path d="M21 21l-4-4" />
          </svg>
          <input
            placeholder="Buscar póliza, cliente, documento, placa…"
            aria-label="Buscar por póliza, cliente o documento"
            maxLength={LIMITE_BUSQUEDA}
            data-testid="por-cobrar-buscador"
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
          />
        </div>
        <Chips
          label="Estado de la cuota"
          todos="todas"
          chips={CHIPS.map((c) => ({ key: c.key, label: c.label, count: conteos[c.key], testId: `chip-cobro-${c.key}` }))}
          active={filtros.estado}
          onChange={(k) => cambiar({ estado: alternarChip(filtros.estado, k, 'todas') })}
        />
        <div style={{ flex: 1 }} />
        <div className="selctl">
          <FiltroMultiple
            etiqueta="Aseguradora"
            todos="Todas las aseguradoras"
            plural="aseguradoras"
            opciones={comoOpciones(datos?.aseguradoras ?? [])}
            valor={filtros.aseguradora}
            onChange={(s) => cambiar({ aseguradora: s })}
            testId="por-cobrar-filtro-aseguradora"
          />
          <FiltroMultiple
            etiqueta="Vendedor"
            todos="Todos los vendedores"
            plural="vendedores"
            opciones={comoOpciones(datos?.vendedores ?? [])}
            valor={filtros.vendedor}
            onChange={(s) => cambiar({ vendedor: s })}
            testId="por-cobrar-filtro-vendedor"
          />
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
        <LimpiarFiltros
          activos={activos}
          onLimpiar={() => cambiar({ estado: [], aseguradora: todos(), vendedor: todos(), desde: '', hasta: '' })}
        />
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
                  <th>Estado de la cuota</th>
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
