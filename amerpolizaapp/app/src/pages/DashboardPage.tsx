import type { ReactNode } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { policies, productionRaw } from '../data/mockData';
import { fmt, millones, productionChart, ramosCartera, variacionClase, variacionTexto } from '../data/helpers';
import { usePuede } from '../components/auth/permisos';
import { destinoDeAccion, obtenerAtencion, obtenerKpis, rutaVerTodo, type Kpis } from '../api/tablero';
import { useConsulta } from '../api/useConsulta';

type TarjetaKpi = {
  clave: string;
  etiqueta: string;
  fondo: string;
  color: string;
  icono: ReactNode;
  valor: (k: Kpis) => string;
  /** Valor exacto al pasar el cursor (CA-5). */
  exacto?: (k: Kpis) => string;
  variacion: (k: Kpis) => number | null;
  /** Texto del prototipo cuando no hay variación (CA-3): nunca "0 %". */
  sinVariacion?: (k: Kpis) => { texto: string; clase: string } | null;
};

const TARJETAS: TarjetaKpi[] = [
  {
    clave: 'activas',
    etiqueta: 'Pólizas activas',
    fondo: 'var(--brand-t)',
    color: 'var(--brand)',
    icono: <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />,
    valor: (k) => new Intl.NumberFormat('es-CO').format(k.polizas_activas.valor),
    variacion: (k) => k.polizas_activas.variacion,
  },
  {
    clave: 'prima',
    etiqueta: 'Prima anual en cartera',
    fondo: 'var(--teal-t)',
    color: 'var(--teal)',
    icono: <path d="M12 1v22M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" />,
    valor: (k) => millones(k.prima_cartera.valor),
    exacto: (k) => fmt(Number(k.prima_cartera.valor)),
    variacion: (k) => k.prima_cartera.variacion,
  },
  {
    clave: 'por-vencer',
    etiqueta: 'Por vencer (30 días)',
    fondo: 'var(--amb-t)',
    color: 'var(--amb)',
    icono: (
      <>
        <circle cx="12" cy="12" r="9" />
        <path d="M12 7v5l3 2" />
      </>
    ),
    valor: (k) => String(k.por_vencer.valor),
    variacion: (k) => k.por_vencer.variacion,
    sinVariacion: (k) => (k.por_vencer.valor > 0 ? { texto: 'Requieren gestión', clase: 'wn' } : null),
  },
  {
    clave: 'renovaciones',
    etiqueta: 'Renovaciones abiertas',
    fondo: 'var(--vio-t)',
    color: 'var(--vio)',
    icono: <path d="M21 2v6h-6M3 12a9 9 0 0 1 15-6.7L21 8M3 22v-6h6M21 12a9 9 0 0 1-15 6.7L3 16" />,
    valor: (k) => String(k.renovaciones_abiertas.valor),
    variacion: (k) => k.renovaciones_abiertas.variacion,
    sinVariacion: (k) => {
      const n = k.renovaciones_abiertas.vencidas;
      return n > 0 ? { texto: n === 1 ? '1 vencida' : `${n} vencidas`, clase: 'dn' } : null;
    },
  },
];

function LineaVariacion({ tarjeta, kpis }: { tarjeta: TarjetaKpi; kpis: Kpis }) {
  const variacion = tarjeta.variacion(kpis);
  const texto = variacionTexto(variacion);
  if (texto !== null && variacion !== null) {
    return (
      <div className={`kpi-dl ${variacionClase(variacion)}`} data-testid={`kpi-${tarjeta.clave}-variacion`}>
        {texto} vs mes anterior
      </div>
    );
  }
  const alterno = tarjeta.sinVariacion?.(kpis) ?? null;
  if (alterno === null) return null;
  return (
    <div className={`kpi-dl ${alterno.clase}`} data-testid={`kpi-${tarjeta.clave}-nota`}>
      {alterno.texto}
    </div>
  );
}

/** HU-021: los cuatro indicadores calculados en el backend, con el diseño del prototipo. */
function Indicadores() {
  const { datos, error, recargar } = useConsulta((signal) => obtenerKpis(signal), []);

  if (error !== null) {
    return (
      <div className="card empty" data-testid="kpis-error" style={{ marginBottom: 20 }}>
        No se pudieron cargar los indicadores: {error.message}
        <div style={{ marginTop: 12 }}>
          <button className="btn btn-sm" type="button" onClick={recargar}>
            Reintentar
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="kpis" data-testid="kpis" aria-busy={datos === null}>
      {TARJETAS.map((t) => (
        <div className="card kpi" key={t.clave} data-testid={`kpi-${t.clave}`}>
          <div className="kpi-ic" style={{ background: t.fondo, color: t.color }}>
            <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              {t.icono}
            </svg>
          </div>
          <div
            className="kpi-num"
            data-testid={`kpi-${t.clave}-valor`}
            title={datos !== null && t.exacto ? t.exacto(datos) : undefined}
          >
            {datos === null ? '…' : t.valor(datos)}
          </div>
          <div className="kpi-lbl">{t.etiqueta}</div>
          {datos !== null && <LineaVariacion tarjeta={t} kpis={datos} />}
        </div>
      ))}
    </div>
  );
}

/** HU-022: bandeja "Requiere tu atención", con el marcado del prototipo (`.att-item`). */
function Bandeja() {
  const navigate = useNavigate();
  const { datos, error, recargar } = useConsulta((signal) => obtenerAtencion(signal), []);

  return (
    <div className="card" data-testid="atencion">
      <div className="sec-hd">
        <div className="sec-t">Requiere tu atención</div>
        <Link to={rutaVerTodo(datos?.ver_todo)} className="link-sm" data-testid="atencion-ver-todo">
          Ver todo →
        </Link>
      </div>
      {error !== null && (
        <div className="empty" data-testid="atencion-error">
          No se pudo cargar la bandeja: {error.message}
          <div style={{ marginTop: 12 }}>
            <button className="btn btn-sm" type="button" onClick={recargar}>
              Reintentar
            </button>
          </div>
        </div>
      )}
      {error === null && datos === null && <div className="empty">Cargando pendientes…</div>}
      {datos !== null && datos.elementos.length === 0 && (
        <div className="empty" data-testid="atencion-vacia">
          No tienes pendientes por ahora
        </div>
      )}
      {datos?.elementos.map((a) => (
        <div className="att-item" key={`${a.tipo}-${a.poliza_id}`} data-testid="atencion-fila" data-tipo={a.tipo}>
          <span className={`att-dot ${a.color}`} />
          <div style={{ flex: 1, minWidth: 0 }}>
            <div className="att-cli">{a.cliente}</div>
            <div className="att-meta">{a.detalle}</div>
          </div>
          <span className={`att-type ${a.color}`} data-testid="atencion-tipo">
            {a.etiqueta_tipo}
          </span>
          <button
            className="btn btn-sm"
            type="button"
            data-testid="atencion-accion"
            onClick={() => navigate(destinoDeAccion(a))}
          >
            {a.etiqueta_accion}
          </button>
        </div>
      ))}
    </div>
  );
}

export default function DashboardPage() {
  const puede = usePuede();
  const production = productionChart(productionRaw);
  const ramos = ramosCartera(policies);

  return (
    <>
      <div className="pagehd">
        <div>
          <h1 className="h1">Resumen de pólizas</h1>
          <p className="psub">Estado general de la cartera · actualizado hoy</p>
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

      <Indicadores />

      <div className="dash-grid">
        <Bandeja />
        <div className="card">
          <div className="sec-hd">
            <div className="sec-t">Producción mensual</div>
          </div>
          <div className="prod-b">
            <div className="prod-head">
              <div className="prod-num">18</div>
              <div className="prod-lbl">pólizas nuevas<br />este mes</div>
              <div style={{ flex: 1 }} />
              <span className="kpi-dl up">▲ 12%</span>
            </div>
            <div className="prodchart">
              {production.map((m) => (
                <div className={`prodcol ${m.cls}`} key={m.m}>
                  <div className="prodbar" style={{ height: m.pct }} />
                  <span className="prodlbl">{m.m}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      <div className="dash-grid" style={{ marginTop: 16 }}>
        <div className="card">
          <div className="sec-hd">
            <div className="sec-t">Cartera por ramo</div>
          </div>
          <div style={{ padding: '8px 0 12px' }}>
            {ramos.map((r) => (
              <div className="ramo-row" key={r.name}>
                <div className="ramo-top">
                  <b>{r.name}</b>
                  <span>{r.count} · {r.label}</span>
                </div>
                <div className="bar">
                  <i style={{ width: r.pct }} />
                </div>
              </div>
            ))}
          </div>
        </div>
        <div className="card">
          <div className="sec-hd">
            <div className="sec-t">Actividad reciente</div>
          </div>
          <div className="timeline" style={{ padding: '10px 18px 16px' }}>
            <div className="tl-item">
              <div className="tl-dot" />
              <div>
                <div className="tl-t">Póliza 994-0024-14 creada</div>
                <div className="tl-d">Hace 2 h · Laura Gómez</div>
              </div>
            </div>
            <div className="tl-item">
              <div className="tl-dot" style={{ background: 'var(--grn)', boxShadow: '0 0 0 3px var(--grn-t)' }} />
              <div>
                <div className="tl-t">Pago registrado · CUM-9932-77</div>
                <div className="tl-d">Hace 5 h · $ 31.500.000</div>
              </div>
            </div>
            <div className="tl-item">
              <div className="tl-dot" style={{ background: 'var(--amb)', boxShadow: '0 0 0 3px var(--amb-t)' }} />
              <div>
                <div className="tl-t">Recordatorio enviado · Orbe Ingeniería</div>
                <div className="tl-d">Ayer · WhatsApp</div>
              </div>
            </div>
            <div className="tl-item">
              <div className="tl-dot" style={{ background: 'var(--teal)', boxShadow: '0 0 0 3px var(--teal-t)' }} />
              <div>
                <div className="tl-t">Renovación completada · VID-2210-33</div>
                <div className="tl-d">Ayer · Andrea Martínez</div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
