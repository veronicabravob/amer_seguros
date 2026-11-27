interface SwitchProps {
  on: boolean;
  onToggle: () => void;
  small?: boolean;
  /** Nombre accesible del interruptor (`aria-label`). */
  label?: string;
  /** `data-testid` opcional, para las pruebas. */
  testId?: string;
  /** Sólo lectura: se ve el valor pero no se puede cambiar (p. ej. sin permiso de edición). */
  disabled?: boolean;
}

/** Toggle matching the prototype's `.switch` styles (with `.notif-row .switch` variant for the smaller size). */
export default function Switch({ on, onToggle, small, label, testId, disabled }: SwitchProps) {
  const tam = small ? { width: 34, height: 20 } : {};
  return (
    <div
      className={`switch${on ? '' : ' off'}`}
      style={disabled ? { ...tam, opacity: 0.5, cursor: 'not-allowed' } : small ? tam : undefined}
      onClick={disabled ? undefined : onToggle}
      role="switch"
      aria-checked={on}
      aria-label={label}
      aria-disabled={disabled || undefined}
      data-testid={testId}
      tabIndex={disabled ? -1 : 0}
      onKeyDown={(e) => {
        if (disabled) return;
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          onToggle();
        }
      }}
    >
      <i style={small ? { width: 16, height: 16, top: 2, left: on ? 16 : 2 } : undefined} />
    </div>
  );
}
