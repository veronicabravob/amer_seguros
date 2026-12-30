import { useState, type ReactNode } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { alturaBarra, fmt, millones, pesos, variacionClase, variacionTexto } from '../data/helpers';
import { usePuede } from '../components/auth/permisos';
import FiltroMultiple from '../components/filtros/FiltroMultiple';
import LimpiarFiltros from '../components/filtros/LimpiarFiltros';
import { claveDe, comoOpciones, contarActivos, todos } from '../components/filtros/seleccion';
import {
  cierreAnterior,
  escribirFiltrosTablero,
  leerFiltrosTablero,
  obtenerOpciones,
  type FiltrosTablero,
  fechaLarga,
  marcasEje,
  nombreDeMes,
  periodoAnterior,
  obtenerResumen,
  rutaCompromiso,
  RUTAS_PARA_HOY,
  rutaCuotasPorVencer,
  type CarteraEdades,
  type ClaveTramo,
  type Composicion,
  type Grupo,
  type Indicadores as DatosIndicadores,
  type MesProduccion,
  type ParaHoy as DatosParaHoy,
  type Renovaciones as DatosRenovaciones,
  type Resumen,
} from '../api/tablero';
import { useConsulta } from '../api/useConsulta';

const entero = (n: number) => new Intl.NumberFormat('es-CO').format(n);
const plural = (n: number, uno: string, varios: string) => `${entero(n)} ${n === 1 ? uno : varios}`;

function Icono({ children }: { children: ReactNode }) {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
      {children}
    </svg>
  );
}

// --- indicadores -----------------------------------------------------------------------------

type Tarjeta = {
  clave: string;
  etiqueta: string;
  fondo: string;
  color: string;
  icono: ReactNode;
  valor: string;
  exacto?: string;
  sufijo?: string;
  nota: { texto: string; clase: string } | null;
};

function nota(variacion: number | null, contra: string): Tarjeta['nota'] {
  const texto = variacionTexto(variacion);
  if (texto === null || variacion === null) return null;
  return { texto: `${texto} vs ${contra}`, clase: variacionClase(variacion) };
}

function tarjetas(ind: DatosIndicadores, fechaCorte: string): Tarjeta[] {
  const periodo = periodoAnterior(fechaCorte);
  const lista: Tarjeta[] = [
    {
      clave: 'vigentes',
      etiqueta: 'Pólizas vigentes',
      fondo: 'var(--brand-t)',
      color: 'var(--brand)',
      icono: <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />,
      valor: entero(ind.polizas_vigentes.valor),
      nota: nota(ind.polizas_vigentes.variacion, `cierre de ${cierreAnterior(fechaCorte)}`),
    },
    {
      clave: 'primas',
      etiqueta: 'Primas del mes',
      fondo: 'var(--teal-t)',
      color: 'var(--teal)',
      icono: <path d="M12 1v22M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" />,
      valor: millones(ind.primas_mes.valor),
      exacto: fmt(Number(ind.primas_mes.valor)),
      sufijo: plural(ind.primas_mes.polizas, 'póliza', 'pólizas'),
      nota: nota(ind.primas_mes.variacion, periodo),
    },
  ];
  if (ind.comisiones_mes !== null) {
    lista.push({
      clave: 'comisiones',
      etiqueta: 'Comisiones del mes',
      fondo: 'var(--grn-t)',
      color: 'var(--grn)',
      icono: (
        <>
          <path d="M19 5L5 19" />
          <circle cx="6.5" cy="6.5" r="2.5" />
          <circle cx="17.5" cy="17.5" r="2.5" />
        </>
      ),
      valor: millones(ind.comisiones_mes.valor),
      exacto: fmt(Number(ind.comisiones_mes.valor)),
      nota: nota(ind.comisiones_mes.variacion, periodo),
    });
  }
  if (ind.cartera !== null) {
    const vencido = Number(ind.cartera.vencido);
    const saldo = Number(ind.cartera.saldo);
    lista.push({
      clave: 'cartera',
      etiqueta: 'Cartera por cobrar',
      fondo: 'var(--amb-t)',
      color: 'var(--amb)',
      icono: (
        <>
          <rect x="2" y="5" width="20" height="14" rx="2" />
          <path d="M2 10h20" />
        </>
      ),
      valor: millones(saldo),
      exacto: fmt(saldo),
      nota:
        vencido > 0
          ? { texto: `${millones(vencido)} vencido (${Math.round((vencido / saldo) * 100)}%)`, clase: 'dn' }
          : saldo > 0
            ? { texto: 'Sin saldo vencido', clase: 'up' }
            : null,
    });
  }
  const vencidas = ind.renovaciones.vencidas_sin_renovar;
  lista.push({
    clave: 'renovaciones',
    etiqueta: 'Por renovar en 30 días',
    fondo: 'var(--vio-t)',
    color: 'var(--vio)',
    icono: <path d="M21 2v6h-6M3 12a9 9 0 0 1 15-6.7L21 8M3 22v-6h6M21 12a9 9 0 0 1-15 6.7L3 16" />,
    valor: entero(ind.renovaciones.polizas),
    exacto: `${fmt(Number(ind.renovaciones.prima))} en prima`,
    sufijo: `${millones(ind.renovaciones.prima)} en prima`,
    nota: vencidas > 0 ? { texto: `${plural(vencidas, 'vencida', 'vencidas')} sin renovar`, clase: 'wn' } : null,
  });
  return lista;
}

function Indicadores({ datos }: { datos: Resumen | null }) {
  if (datos === null) {
    return (
      <div className="tb-kpis" data-testid="kpis" aria-busy="true">
        {[0, 1, 2, 3, 4].map((n) => (
          <div className="card tb-kpi" key={n}>
            <div className="kpi-num">…</div>
          </div>
        ))}
      </div>
    );
  }
  return (
    <div className="tb-kpis" data-testid="kpis">
      {tarjetas(datos.indicadores, datos.fecha_corte).map((t) => (
        <div className="card tb-kpi" key={t.clave} data-testid={`kpi-${t.clave}`}>
          <div className="tb-kpi-hd">
            <span className="tb-kpi-ic" style={{ background: t.fondo, color: t.color }}>
              <Icono>{t.icono}</Icono>
            </span>
            <span className="kpi-lbl">{t.etiqueta}</span>
          </div>
          <div className="tb-kpi-val">
            <span className="kpi-num" data-testid={`kpi-${t.clave}-valor`} title={t.exacto}>
              {t.valor}
            </span>
            {t.sufijo && <span className="tb-kpi-suf">{t.sufijo}</span>}
          </div>
          {t.nota && (
            <div className={`kpi-dl ${t.nota.clase}`} data-testid={`kpi-${t.clave}-nota`}>
              {t.nota.texto}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}

// --- producción ------------------------------------------------------------------------------

function Produccion({ serie }: { serie: MesProduccion[] }) {
  const [elegido, setElegido] = useState<string | null>(null);
  const conComision = serie.some((m) => m.comision !== null);
  const mayor = Math.max(0, ...serie.map((m) => Number(m.prima)), ...serie.map((m) => Number(m.comision ?? 0)));
  const marcas = marcasEje(mayor);
  const tope = marcas[marcas.length - 1] || 1;
  const sinDatos = mayor === 0;
  const mes = serie.find((m) => m.mes === elegido) ?? serie[serie.length - 1];
  const nombreMes = (m: MesProduccion) => nombreDeMes(m.mes);
  const titulo = nombreMes(mes);

  return (
    <div className="card tb-card tb-span2" data-testid="produccion">
      <div className="sec-hd">
        <div className="sec-t">Producción de los últimos 12 meses</div>
        {conComision && !sinDatos && (
          <div className="tb-leyenda" aria-hidden="true">
            <span>
              <i className="tb-sw pri" /> Primas
            </span>
            <span>
              <i className="tb-sw com" /> Comisiones
            </span>
          </div>
        )}
      </div>
      {sinDatos ? (
        <div className="tb-vacio" data-testid="produccion-vacia">
          Aún no hay producción registrada
        </div>
      ) : (
        <div className="tb-body">
          <div className="tb-lectura" data-testid="produccion-lectura" aria-live="polite">
            <span className="tb-lectura-mes">
              {titulo.charAt(0).toUpperCase() + titulo.slice(1)}
              {mes.actual && ' (en curso)'}
            </span>
            <span>
              <b title={fmt(Number(mes.prima))}>{millones(mes.prima)}</b> en primas
            </span>
            {mes.comision !== null && (
              <span>
                <b title={fmt(Number(mes.comision))}>{millones(mes.comision)}</b> en comisiones
              </span>
            )}
            <span>{plural(mes.polizas, 'póliza', 'pólizas')}</span>
          </div>
          <div className="tb-chart">
            <div className="tb-plot">
              {marcas.map((m) => (
                <div className="tb-guia" key={m} style={{ bottom: `${(m / tope) * 100}%` }}>
                  <span>{m === 0 ? '$0' : millones(m)}</span>
                </div>
              ))}
              <div className="tb-cols" onMouseLeave={() => setElegido(null)}>
                {serie.map((m) => (
                  <button
                    type="button"
                    key={m.mes}
                    className={`tb-col${m.mes === mes.mes ? ' on' : ''}${m.actual ? ' hoy' : ''}`}
                    data-testid={`prod-mes-${m.mes}`}
                    data-prima={m.prima}
                    aria-label={`${nombreMes(m)}: ${fmt(Number(m.prima))} en primas${
                      m.comision !== null ? `, ${fmt(Number(m.comision))} en comisiones` : ''
                    }, ${plural(m.polizas, 'póliza', 'pólizas')}`}
                    aria-pressed={m.mes === mes.mes}
                    onMouseEnter={() => setElegido(m.mes)}
                    onFocus={() => setElegido(m.mes)}
                    onClick={() => setElegido(m.mes)}
                  >
                    <span className="tb-barras">
                      <i className="tb-b pri" style={{ height: alturaBarra(Number(m.prima), tope) }} />
                      {m.comision !== null && (
                        <i className="tb-b com" style={{ height: alturaBarra(Number(m.comision), tope) }} />
                      )}
                    </span>
                    <span className="tb-mes">{m.etiqueta}</span>
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// --- «Para hoy» ------------------------------------------------------------------------------

function FilaHoy(props: { a: string; color: string; texto: string; valor: number; detalle?: string; testid: string }) {
  const { a, color, texto, valor, detalle, testid } = props;
  return (
    <Link to={a} className={`tb-hoy${valor === 0 ? ' cero' : ''}`} data-testid={testid}>
      <span className="tb-punto" style={{ background: valor === 0 ? 'var(--line)' : color }} />
      <span className="tb-hoy-t">
        {texto}
        {detalle && <span className="tb-hoy-d">{detalle}</span>}
      </span>
      <b className="tb-hoy-n" data-testid={`${testid}-valor`}>
        {entero(valor)}
      </b>
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
        <path d="M9 18l6-6-6-6" />
      </svg>
    </Link>
  );
}

function ParaHoy({ datos }: { datos: DatosParaHoy }) {
  const { vencidas, por_vencer: porVencer, cuotas_vencidas: cuotas, compromisos } = datos;
  const proximas = datos.cuotas_por_vencer ?? null;
  const total = vencidas + porVencer + (cuotas?.cuotas ?? 0) + (proximas?.cuotas ?? 0) + (compromisos?.total ?? 0);
  return (
    <div className="card tb-card" data-testid="para-hoy">
      <div className="sec-hd">
        <div className="sec-t">Para hoy</div>
      </div>
      {total === 0 ? (
        <div className="tb-vacio" data-testid="para-hoy-vacio">
          No tienes pendientes por ahora
        </div>
      ) : (
        <div className="tb-hoy-lista">
          <FilaHoy
            a={RUTAS_PARA_HOY.vencidas}
            color="var(--red)"
            texto="Vencidas sin renovar"
            valor={vencidas}
            testid="hoy-vencidas"
          />
          <FilaHoy
            a={RUTAS_PARA_HOY.porVencer}
            color="var(--amb)"
            texto="Vencen en los próximos 30 días"
            valor={porVencer}
            testid="hoy-por-vencer"
          />
          {cuotas !== null && (
            <FilaHoy
              a={RUTAS_PARA_HOY.cuotasVencidas}
              color="var(--red)"
              texto="Cuotas vencidas por cobrar"
              detalle={cuotas.cuotas > 0 ? `${millones(cuotas.saldo)} en mora` : undefined}
              valor={cuotas.cuotas}
              testid="hoy-cuotas"
            />
          )}
          {proximas !== null && (
            <FilaHoy
              a={rutaCuotasPorVencer(proximas.dias)}
              color="var(--amb)"
              texto={`Cuotas por vencer (${proximas.dias} días)`}
              detalle={proximas.cuotas > 0 ? `${millones(proximas.saldo)} por cobrar` : undefined}
              valor={proximas.cuotas}
              testid="para-hoy-cuotas-por-vencer"
            />
          )}
          {compromisos !== null && (
            <div className="tb-comp" data-testid="hoy-compromisos">
              <div className="tb-comp-t">
                <span className="tb-punto" style={{ background: compromisos.total ? 'var(--amb)' : 'var(--line)' }} />
                Compromisos de cobro para hoy
                <b className="tb-hoy-n" data-testid="hoy-compromisos-valor">
                  {entero(compromisos.total)}
                </b>
              </div>
              {compromisos.elementos.map((c) => (
                <Link
                  key={c.poliza_id}
                  to={rutaCompromiso(c.poliza_id)}
                  className="tb-comp-f"
                  data-testid="hoy-compromiso"
                  title={`${c.numero} · ${c.cliente} · saldo ${pesos(c.saldo)}`}
                >
                  <span className="mono">{c.numero}</span>
                  <span className="tb-comp-c">{c.cliente}</span>
                  <span className="money">{millones(c.saldo)}</span>
                </Link>
              ))}
              {compromisos.total > compromisos.elementos.length && (
                <div className="tb-comp-mas">
                  y {plural(compromisos.total - compromisos.elementos.length, 'más', 'más')} en la bitácora de cada póliza
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// --- renovaciones ----------------------------------------------------------------------------

function Renovaciones({ datos }: { datos: DatosRenovaciones }) {
  const mayor = Math.max(0, ...datos.ventanas.map((v) => Number(v.prima)));
  const sinVentanas = datos.ventanas.every((v) => v.polizas === 0);
  const r = datos.resultado;
  const total = r.renovadas + r.sin_renovar + r.no_renovables;
  const partesResultado = [
    { clave: 'renovadas', texto: 'renovadas', n: r.renovadas, color: 'var(--grn)' },
    { clave: 'sin-renovar', texto: 'sin renovar', n: r.sin_renovar, color: 'var(--amb)' },
    { clave: 'no-renovables', texto: 'no renovables', n: r.no_renovables, color: 'var(--mut)' },
  ];
  return (
    <div className="card tb-card" data-testid="renovaciones">
      <div className="sec-hd">
        <div className="sec-t">Renovaciones</div>
        <Link to={RUTAS_PARA_HOY.porVencer} className="link-sm" data-testid="renovaciones-ver">
          Ver por vencer
        </Link>
      </div>
      <div className="tb-body">
        {sinVentanas ? (
          <div className="tb-vacio sm" data-testid="renovaciones-vacia">
            Sin renovaciones en los próximos 90 días
          </div>
        ) : (
          datos.ventanas.map((v) => (
            <div className="tb-fila" key={v.desde} data-testid="renovacion-ventana">
              <div className="tb-fila-top">
                <b>
                  {v.desde}–{v.hasta} días
                </b>
                <span>
                  {plural(v.polizas, 'póliza', 'pólizas')} · <span title={fmt(Number(v.prima))}>{millones(v.prima)}</span>
                </span>
              </div>
              <div className="bar">
                <i style={{ width: alturaBarra(Number(v.prima), mayor) }} />
              </div>
            </div>
          ))
        )}
        <div className="tb-resultado" data-testid="renovaciones-resultado">
          <div className="tb-fila-top">
            <b>Vencimientos de los últimos {r.dias} días</b>
            {r.porcentaje_renovado !== null && (
              <span data-testid="renovaciones-porcentaje">
                {new Intl.NumberFormat('es-CO', { maximumFractionDigits: 1 }).format(r.porcentaje_renovado)} %
                renovado
              </span>
            )}
          </div>
          {total === 0 ? (
            <div className="tb-nota">Ninguna póliza venció en ese periodo</div>
          ) : (
            <>
              <div className="tb-seg delgada" aria-hidden="true">
                {partesResultado
                  .filter((p) => p.n > 0)
                  .map((p) => (
                    <i key={p.clave} style={{ flexGrow: p.n, background: p.color }} />
                  ))}
              </div>
              <div className="tb-leyenda fila">
                {partesResultado.map((p) => (
                  <span key={p.clave} data-testid={`resultado-${p.clave}`}>
                    <i className="tb-punto" style={{ background: p.color }} /> {entero(p.n)} {p.texto}
                  </span>
                ))}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

// --- cartera por edades ----------------------------------------------------------------------

const COLOR_TRAMO: Record<ClaveTramo, string> = {
  al_dia: 'var(--grn)',
  d1_30: 'var(--amb)',
  d31_60: 'color-mix(in srgb, var(--amb) 45%, var(--red))',
  d60: 'var(--red)',
};

function Cartera({ datos }: { datos: CarteraEdades }) {
  const vacia = Number(datos.saldo) === 0;
  return (
    <div className="card tb-card" data-testid="cartera">
      <div className="sec-hd">
        <div className="sec-t">Cartera por edades</div>
        <Link to={RUTAS_PARA_HOY.porCobrar} className="link-sm" data-testid="cartera-ver">
          Ver Por cobrar
        </Link>
      </div>
      {vacia ? (
        <div className="tb-vacio" data-testid="cartera-vacia">
          No hay saldo por cobrar
        </div>
      ) : (
        <div className="tb-body">
          <div className="tb-total">
            <span className="kpi-num" title={fmt(Number(datos.saldo))}>
              {millones(datos.saldo)}
            </span>
            <span className="tb-kpi-suf">por cobrar</span>
          </div>
          <div
            className="tb-seg"
            role="img"
            aria-label={datos.tramos.map((t) => `${t.etiqueta}: ${fmt(Number(t.saldo))}`).join('; ')}
          >
            {datos.tramos
              .filter((t) => Number(t.saldo) > 0)
              .map((t) => (
                <i key={t.clave} style={{ flexGrow: Number(t.saldo), background: COLOR_TRAMO[t.clave] }}>
                  {t.porcentaje >= 12 && `${Math.round(t.porcentaje)}%`}
                </i>
              ))}
          </div>
          <div className="tb-tramos">
            {datos.tramos.map((t) => (
              <div className="tb-tramo" key={t.clave} data-testid={`tramo-${t.clave}`}>
                <span className="tb-punto" style={{ background: COLOR_TRAMO[t.clave] }} />
                <span className="tb-tramo-t">{t.etiqueta}</span>
                <span className="tb-tramo-n">{plural(t.cuotas, 'cuota', 'cuotas')}</span>
                <b title={fmt(Number(t.saldo))}>{millones(t.saldo)}</b>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// --- composición -----------------------------------------------------------------------------

type Vista = 'aseguradoras' | 'ramos' | 'vendedores';
const VISTAS: { clave: Vista; texto: string }[] = [
  { clave: 'aseguradoras', texto: 'Aseguradora' },
  { clave: 'ramos', texto: 'Ramo' },
  { clave: 'vendedores', texto: 'Vendedor' },
];

function Composicion({ datos }: { datos: Composicion }) {
  const [vista, setVista] = useState<Vista>('aseguradoras');
  const disponibles = VISTAS.filter((v) => datos[v.clave] !== null);
  const grupos: Grupo[] = datos[vista] ?? [];
  const mayor = Math.max(0, ...grupos.map((g) => g.porcentaje));
  return (
    <div className="card tb-card" data-testid="composicion">
      <div className="sec-hd">
        <div className="sec-t">Cartera vigente</div>
        <div className="seg" role="group" aria-label="Agrupar la cartera vigente por">
          {disponibles.map((v) => (
            <button
              key={v.clave}
              type="button"
              className={vista === v.clave ? 'on' : ''}
              aria-pressed={vista === v.clave}
              onClick={() => setVista(v.clave)}
              data-testid={`composicion-${v.clave}`}
            >
              {v.texto}
            </button>
          ))}
        </div>
      </div>
      {grupos.length === 0 ? (
        <div className="tb-vacio" data-testid="composicion-vacia">
          Sin pólizas vigentes
        </div>
      ) : (
        <div className="tb-body tb-grupos">
          {grupos.map((g) => (
            <div className="tb-fila" key={g.nombre} data-testid="grupo-fila">
              <div className="tb-fila-top">
                <b className="tb-recorte" data-testid="grupo-nombre" title={g.nombre}>
                  {g.nombre === 'Otros' ? `Otros (${g.otros})` : g.nombre}
                </b>
                <span
                  data-testid="grupo-valores"
                  title={`${plural(g.polizas, 'póliza', 'pólizas')} · ${fmt(Number(g.prima))}${
                    g.comision !== null ? ` · comisión ${fmt(Number(g.comision))}` : ''
                  }`}
                >
                  {millones(g.prima)} · {Math.round(g.porcentaje)}%
                </span>
              </div>
              <div className="bar">
                <i className="pri" style={{ width: alturaBarra(g.porcentaje, mayor) }} />
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// --- página ----------------------------------------------------------------------------------

export default function DashboardPage() {
  const puede = usePuede();
  // HU-047: filtros en la URL con la convención común; todos los bloques salen de la cartera filtrada.
  const [params, setParams] = useSearchParams();
  const filtros = leerFiltrosTablero(params);
  const clave = [filtros.aseguradora, filtros.ramo, filtros.vendedor].map(claveDe).join(';');
  const { datos, error, recargar } = useConsulta((signal) => obtenerResumen(signal, filtros), [clave]);
  const opciones = useConsulta(() => obtenerOpciones(), []);
  const vendedores = opciones.datos?.vendedores ?? [];
  const activos = contarActivos(filtros.aseguradora, filtros.ramo, filtros.vendedor);

  function cambiar(cambio: Partial<FiltrosTablero>) {
    setParams(escribirFiltrosTablero({ ...filtros, ...cambio }), { replace: true });
  }

  return (
    <div className="tb">
      <div className="pagehd tb-hd">
        <div>
          <h1 className="h1">{datos?.alcance === 'propia' ? 'Resumen de tu cartera' : 'Resumen de la agencia'}</h1>
          <p className="psub" data-testid="tablero-alcance">
            {datos === null
              ? 'Cargando…'
              : `Corte al ${fechaLarga(datos.fecha_corte)} · ${
                  datos.alcance === 'propia' ? 'sólo tus pólizas' : 'toda la agencia'
                }`}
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

      <div className="toolbar" data-testid="tablero-filtros">
        <div className="selctl">
          <FiltroMultiple
            etiqueta="Aseguradora"
            todos="Todas las aseguradoras"
            plural="aseguradoras"
            opciones={comoOpciones(opciones.datos?.aseguradoras ?? [])}
            cargando={opciones.cargando}
            valor={filtros.aseguradora}
            onChange={(s) => cambiar({ aseguradora: s })}
            testId="tablero-filtro-aseguradora"
          />
          <FiltroMultiple
            etiqueta="Ramo"
            todos="Todos los ramos"
            plural="ramos"
            opciones={comoOpciones(opciones.datos?.ramos ?? [])}
            cargando={opciones.cargando}
            valor={filtros.ramo}
            onChange={(s) => cambiar({ ramo: s })}
            testId="tablero-filtro-ramo"
          />
          {(vendedores.length > 0 || filtros.vendedor.valores.length > 0) && datos?.alcance !== 'propia' && (
            <FiltroMultiple
              etiqueta="Vendedor"
              todos="Todos los vendedores"
              plural="vendedores"
              opciones={comoOpciones(vendedores)}
              valor={filtros.vendedor}
              onChange={(s) => cambiar({ vendedor: s })}
              testId="tablero-filtro-vendedor"
            />
          )}
        </div>
        <LimpiarFiltros
          activos={activos}
          onLimpiar={() => cambiar({ aseguradora: todos(), ramo: todos(), vendedor: todos() })}
        />
      </div>

      {error !== null ? (
        <div className="card empty" data-testid="tablero-error">
          No se pudo cargar el tablero: {error.message}
          <div style={{ marginTop: 12 }}>
            <button className="btn btn-sm" type="button" onClick={recargar}>
              Reintentar
            </button>
          </div>
        </div>
      ) : (
        <>
          <Indicadores datos={datos} />
          {datos !== null && (
            <div className="tb-grid">
              <Produccion serie={datos.produccion.serie} />
              <ParaHoy datos={datos.para_hoy} />
              <Renovaciones datos={datos.renovaciones} />
              {datos.cartera !== null && <Cartera datos={datos.cartera} />}
              <Composicion datos={datos.composicion} />
            </div>
          )}
        </>
      )}
    </div>
  );
}
