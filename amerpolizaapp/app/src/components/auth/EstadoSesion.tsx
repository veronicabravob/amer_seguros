/**
 * Pantallas mínimas mientras se averigua la sesión: cargando, o error al consultarla.
 *
 * Usan el fondo y la tarjeta de la aplicación (`.card`, `.empty`, `.login-err`, `.btn`)
 * para no dejar la pantalla en blanco ni inventar estilos.
 */

import type { ApiError } from '../../api/client';

export function CargandoSesion() {
  return (
    <div className="sesion-estado">
      <div className="empty" role="status" aria-live="polite" data-testid="sesion-cargando">
        Cargando…
      </div>
    </div>
  );
}

export function ErrorSesion({ error, onReintentar }: { error: ApiError; onReintentar: () => void }) {
  const mensaje = error.transitorio
    ? 'No se pudo conectar con el servidor. Revisa tu conexión e inténtalo de nuevo.'
    : error.message;

  return (
    <div className="sesion-estado">
      <div className="card pad sesion-estado-box" data-testid="sesion-error">
        <div className="login-err" role="alert">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
            <circle cx="12" cy="12" r="9" />
            <path d="M12 7v6" />
            <path d="M12 16.5v.5" />
          </svg>
          {mensaje}
        </div>
        <button
          type="button"
          className="btn btn-pri"
          onClick={onReintentar}
          data-testid="btn-reintentar-sesion"
        >
          Reintentar
        </button>
      </div>
    </div>
  );
}
