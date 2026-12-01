import type { KeyboardEvent } from 'react';

export interface ChipDef {
  key: string;
  label: string;
  count: number;
  /** `data-testid` opcional del chip, para las pruebas E2E. */
  testId?: string;
}

interface ChipsProps {
  chips: ChipDef[];
  /**
   * El chip activo, o los activos cuando los chips son de selección múltiple (HU-047). Con una
   * lista vacía queda encendido el chip `todos`.
   */
  active: string | string[];
  onChange: (key: string) => void;
  /** Clave del chip «Todos» (HU-047): encendido cuando no hay ningún otro. */
  todos?: string;
  /** Nombre del grupo para lectores de pantalla («Estado»). */
  label?: string;
}

/**
 * Chips de estado. Con `active` como lista son de selección múltiple (HU-047, patrón único de la
 * aplicación): «Todos» limpia y cada chip se suma o se quita (ver `alternarChip`).
 */
export default function Chips({ chips, active, onChange, todos, label }: ChipsProps) {
  const activos = Array.isArray(active) ? active : [active];
  const encendido = (key: string) => activos.includes(key) || (activos.length === 0 && key === todos);

  function tecla(e: KeyboardEvent<HTMLDivElement>, key: string) {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      onChange(key);
    }
  }

  return (
    <div className="chips" role="group" aria-label={label}>
      {chips.map((c) => (
        <div
          key={c.key}
          className={`chip${encendido(c.key) ? ' on' : ''}`}
          onClick={() => onChange(c.key)}
          onKeyDown={(e) => tecla(e, c.key)}
          role="button"
          tabIndex={0}
          aria-pressed={encendido(c.key)}
          data-testid={c.testId}
        >
          {c.label}
          <span className="chip-ct">{c.count}</span>
        </div>
      ))}
    </div>
  );
}
