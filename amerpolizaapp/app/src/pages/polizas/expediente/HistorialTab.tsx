/** HU-030 — pestaña "Historial" del detalle de la póliza: sólo lectura (CA-5). */

import { Link } from 'react-router-dom';
import { ETIQUETA_CAMBIO, historialDePoliza, textoDeCambio, type EntradaHistorial } from '../../../api/expediente';
import { useConsulta } from '../../../api/useConsulta';
import { fechaCorta } from '../../../data/fechas';

/** Color del punto de la línea de tiempo por tipo de evento (variables del sistema de diseño). */
const COLOR: Record<string, string> = {
  creacion: 'var(--brand)',
  renovacion: 'var(--grn)',
  estado: 'var(--amb)',
  anexo: 'var(--brand)',
  archivo: 'var(--mut)',
  cobro: 'var(--amb)',
  pago: 'var(--grn)',
  siniestro: 'var(--red)',
  edicion: 'var(--mut)',
};

function hora(iso: string): string {
  const fecha = new Date(iso);
  return Number.isNaN(fecha.getTime())
    ? ''
    : `${fechaCorta(iso)} · ${String(fecha.getHours()).padStart(2, '0')}:${String(fecha.getMinutes()).padStart(2, '0')}`;
}

export default function HistorialTab({ polizaId }: { polizaId: number }) {
  const historial = useConsulta((signal) => historialDePoliza(polizaId, signal), [polizaId]);

  return (
    <div className="card" data-testid="historial">
      <div className="sc-hd">Historial completo</div>
      <div className="timeline" style={{ padding: '10px 20px 18px' }}>
        {historial.error !== null ? (
          <div className="empty">{historial.error.message}</div>
        ) : historial.datos === null ? (
          <div className="empty">Cargando historial…</div>
        ) : historial.datos.length === 0 ? (
          <div className="empty">Sin eventos registrados</div>
        ) : (
          historial.datos.map((e) => <Entrada key={e.id} entrada={e} polizaId={polizaId} />)
        )}
      </div>
    </div>
  );
}

function Entrada({ entrada: e, polizaId }: { entrada: EntradaHistorial; polizaId: number }) {
  const color = COLOR[e.tipo] ?? 'var(--brand)';
  return (
    <div className="tl-item" data-testid="historial-item" data-tipo={e.tipo}>
      <div className="tl-dot" style={{ background: color }} />
      <div style={{ minWidth: 0 }}>
        <div className="tl-t">
          <span className="badge st-off" style={{ marginRight: 8 }} data-testid="historial-tipo">{e.etiqueta}</span>
          {e.resumen}
        </div>
        {e.poliza_id !== polizaId && (
          <div className="tl-d">
            Póliza <Link to={`/polizas/${e.poliza_id}`} className="mono">{e.poliza_numero}</Link>
          </div>
        )}
        {e.cambios.map((c) => (
          <div key={c.campo} className="tl-d" data-testid="historial-cambio">
            {ETIQUETA_CAMBIO[c.campo] ?? c.campo}: {textoDeCambio(c.campo, c.antes)} → {textoDeCambio(c.campo, c.despues)}
          </div>
        ))}
        <div className="tl-d" data-testid="historial-autor">
          {hora(e.fecha)} · {e.usuario ?? 'Sistema'}
        </div>
      </div>
    </div>
  );
}
