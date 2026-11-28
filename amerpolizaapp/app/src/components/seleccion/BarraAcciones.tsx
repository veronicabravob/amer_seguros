import type { ReactNode } from 'react';
import { textoSeleccion, type Sustantivo } from '../../data/seleccion';

/** Barra de acciones masivas (HU-024 CA-1, CA-2, CA-3): conteo, acciones y "Limpiar". */
export default function BarraAcciones({
  cantidad,
  todas,
  sustantivo,
  onLimpiar,
  children,
}: {
  cantidad: number;
  /** CA-2: están marcadas todas las filas de la página visible. */
  todas: boolean;
  sustantivo: Sustantivo;
  onLimpiar: () => void;
  children?: ReactNode;
}) {
  if (cantidad === 0) return null;
  return (
    <div className="bulkbar" data-testid="bulkbar" role="region" aria-label="Acciones sobre la selección">
      <span className="bulk-n" data-testid="bulk-conteo">
        {textoSeleccion(cantidad, sustantivo)}
        {todas && (
          <span data-testid="bulk-todas" style={{ fontWeight: 500, opacity: 0.8 }}>
            {` · ${sustantivo.femenino ? 'todas las' : 'todos los'} de esta página`}
          </span>
        )}
      </span>
      {children}
      <div className="bulk-sp" />
      <button className="bulkbtn" onClick={onLimpiar} type="button" data-testid="bulk-limpiar">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
          <path d="M18 6L6 18M6 6l12 12" />
        </svg>
        Limpiar
      </button>
    </div>
  );
}
