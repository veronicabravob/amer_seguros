/**
 * Pantalla de ingreso (CA-1, CA-2, CA-3, CA-4).
 *
 * No inventa diseño: reutiliza el degradado y el logo de la barra lateral, y arma el
 * formulario con las clases de formulario que ya usan las demás pantallas.
 */

import { useState, type FormEvent } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { ApiError } from '../../api/client';
import { CargandoSesion } from '../../components/auth/EstadoSesion';
import { useSesion } from '../../context/useSesion';

type EstadoRuta = { desde?: { pathname: string; search?: string; hash?: string } };

type ErroresCampo = { correo?: string; password?: string };

/** Lo que la persona encuentra al entrar. Sólo informa: no son enlaces. */
const PROPUESTAS = [
  {
    titulo: 'Clientes y pólizas',
    texto: 'La ficha de cada cliente con sus pólizas y su vigencia',
    icono: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
        <path d="M12 3l7 3v6c0 4.5-3 7.7-7 9-4-1.3-7-4.5-7-9V6l7-3Z" />
        <path d="M9 12l2 2 4-4" />
      </svg>
    ),
  },
  {
    titulo: 'Renovaciones',
    texto: 'Las pólizas por vencer, a tiempo para renovarlas',
    icono: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
        <path d="M20 12a8 8 0 1 1-2.3-5.6" />
        <path d="M20 4v5h-5" />
      </svg>
    ),
  },
  {
    titulo: 'Comisiones y cobros',
    texto: 'Cuotas, cartera y comisiones por aseguradora',
    icono: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
        <rect x="3" y="6" width="18" height="13" rx="2" />
        <path d="M3 10h18" />
        <path d="M7 15h4" />
      </svg>
    ),
  },
];

/** Validación mínima en el cliente: que no falte nada. Lo demás lo decide el API. */
function validar(correo: string, password: string): ErroresCampo {
  const errores: ErroresCampo = {};
  if (correo.trim() === '') errores.correo = 'Escribe tu correo';
  if (password === '') errores.password = 'Escribe tu contraseña';
  return errores;
}

export default function LoginPage() {
  const { usuario, cargando, ingresar } = useSesion();
  const navegar = useNavigate();
  const ubicacion = useLocation();

  const [correo, setCorreo] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [erroresCampo, setErroresCampo] = useState<ErroresCampo>({});
  const [enviando, setEnviando] = useState(false);
  const [verPassword, setVerPassword] = useState(false);

  // La ruta que se pidió antes de llegar aquí (CA-4); si no hay, el tablero.
  const estado = ubicacion.state as EstadoRuta | null;
  const destino = estado?.desde
    ? `${estado.desde.pathname}${estado.desde.search ?? ''}${estado.desde.hash ?? ''}`
    : '/dashboard';

  if (cargando) {
    return <CargandoSesion />;
  }

  if (usuario !== null) {
    return <Navigate to={destino} replace />;
  }

  async function enviar(evento: FormEvent) {
    evento.preventDefault();
    setError(null);
    const errores = validar(correo, password);
    setErroresCampo(errores);
    if (errores.correo !== undefined || errores.password !== undefined) {
      return;
    }
    setEnviando(true);
    try {
      await ingresar(correo, password);
      navegar(destino, { replace: true });
    } catch (fallo) {
      setError(
        fallo instanceof ApiError && !fallo.sinConexion
          ? fallo.message
          : 'No se pudo conectar con el servidor',
      );
      // El correo se conserva; la contraseña se vacía.
      setPassword('');
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="login-wrap">
      <aside className="login-hero">
        <div className="login-hero-in">
          <img src="/assets/amer-logo-white.png" alt="AMER Seguros" className="login-logo" />

          <div className="login-hero-c">
            <div className="login-hero-t">Gestión de pólizas de la agencia</div>
            <p className="login-hero-s">
              Clientes, pólizas, renovaciones y comisiones en un solo lugar. Ingresa con tu
              cuenta para ver la información de tu agencia.
            </p>

            <ul className="login-props">
              {PROPUESTAS.map((p) => (
                <li key={p.titulo} className="login-prop">
                  <span className="login-prop-ic" aria-hidden="true">
                    {p.icono}
                  </span>
                  <span>
                    <span className="login-prop-t">{p.titulo}</span>
                    <span className="login-prop-s">{p.texto}</span>
                  </span>
                </li>
              ))}
            </ul>
          </div>

          <div className="login-hero-f">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <rect x="5" y="11" width="14" height="10" rx="2" />
              <path d="M8 11V8a4 4 0 0 1 8 0v3" />
            </svg>
            Acceso sólo para el equipo de AMER Seguros
          </div>
        </div>
      </aside>

      <main className="login-main">
        <div className="login-box">
          <div className="card login-card">
            <div className="login-card-hd">
              <h1 className="h1">Ingresar</h1>
              <p className="psub">Usa el correo con el que te registró tu administrador</p>
            </div>

            {error !== null && (
              <div className="login-err" role="alert" data-testid="login-error">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
                  <circle cx="12" cy="12" r="9" />
                  <path d="M12 7v6" />
                  <path d="M12 16.5v.5" />
                </svg>
                {error}
              </div>
            )}

            <form className="fgrid" onSubmit={enviar} noValidate>
              <div className="field full">
                <label className="lbl" htmlFor="correo">
                  Correo <span className="req">*</span>
                </label>
                <input
                  id="correo"
                  className="inp"
                  type="email"
                  name="correo"
                  autoComplete="username"
                  placeholder="nombre.apellido@amerseguros.com"
                  value={correo}
                  onChange={(e) => setCorreo(e.target.value)}
                  required
                  aria-required="true"
                  aria-invalid={erroresCampo.correo !== undefined}
                  aria-describedby={erroresCampo.correo !== undefined ? 'correo-error' : undefined}
                  autoFocus
                  data-testid="login-correo"
                />
                {erroresCampo.correo !== undefined && (
                  <span id="correo-error" className="hint req" data-testid="login-correo-error">
                    {erroresCampo.correo}
                  </span>
                )}
              </div>

              <div className="field full">
                <label className="lbl" htmlFor="password">
                  Contraseña <span className="req">*</span>
                </label>
                <div className="login-pass">
                  <input
                    id="password"
                    className="inp"
                    type={verPassword ? 'text' : 'password'}
                    name="password"
                    autoComplete="current-password"
                    placeholder="Tu contraseña"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                    aria-required="true"
                    aria-invalid={erroresCampo.password !== undefined}
                    aria-describedby={
                      erroresCampo.password !== undefined ? 'password-error' : undefined
                    }
                    data-testid="login-password"
                  />
                  {/* Su nombre no repite «Contraseña» para no competir con la etiqueta del campo. */}
                  <button
                    type="button"
                    className="login-ver"
                    aria-label={verPassword ? 'Ocultar lo escrito' : 'Mostrar lo escrito'}
                    aria-pressed={verPassword}
                    aria-controls="password"
                    onClick={() => setVerPassword((v) => !v)}
                    data-testid="login-ver-password"
                  >
                    {verPassword ? (
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                        <path d="M3 3l18 18" />
                        <path d="M10.6 5.1A10.9 10.9 0 0 1 12 5c5.5 0 9 5.5 9 7a9.8 9.8 0 0 1-2.4 3.4" />
                        <path d="M6.6 6.6C4.3 8 3 10.6 3 12c0 1.5 3.5 7 9 7a9.6 9.6 0 0 0 5.4-1.6" />
                        <path d="M9.9 9.9a3 3 0 0 0 4.2 4.2" />
                      </svg>
                    ) : (
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                        <path d="M3 12c0-1.5 3.5-7 9-7s9 5.5 9 7-3.5 7-9 7-9-5.5-9-7Z" />
                        <circle cx="12" cy="12" r="3" />
                      </svg>
                    )}
                  </button>
                </div>
                {erroresCampo.password !== undefined && (
                  <span id="password-error" className="hint req" data-testid="login-password-error">
                    {erroresCampo.password}
                  </span>
                )}
              </div>

              <div className="field full">
                <button
                  type="submit"
                  className="btn btn-pri"
                  disabled={enviando}
                  data-testid="login-enviar"
                >
                  {enviando ? 'Ingresando…' : 'Ingresar'}
                </button>
              </div>
            </form>

            <p className="login-ayuda">
              ¿Problemas para entrar? Habla con tu administrador.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
