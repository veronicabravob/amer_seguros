/**
 * Respuesta de la interfaz a una sección sin permiso (HU-002 CA-5).
 *
 * Se pinta dentro del marco de la aplicación con las clases que ya existen: cabecera de
 * página (`.pagehd`, `.h1`, `.psub`) y una tarjeta con el estado vacío (`.card`, `.empty`).
 */

import { Link } from 'react-router-dom';

export default function SinPermiso() {
  return (
    <>
      <div className="pagehd">
        <div>
          <h1 className="h1">Acceso restringido</h1>
          <p className="psub">Tu rol no incluye esta sección del sistema</p>
        </div>
      </div>
      <div className="card">
        <div className="empty" role="alert" data-testid="sin-permiso">
          <p>No tienes permiso para ver esta sección.</p>
          <Link to="/dashboard" className="btn" data-testid="sin-permiso-inicio">
            Volver a Inicio
          </Link>
        </div>
      </div>
    </>
  );
}
