/**
 * Puerta de todas las pantallas de la aplicación (CA-4).
 *
 * Sin sesión no se llega a ninguna ruta distinta de /login, y la ruta que se había pedido
 * se guarda para volver a ella justo después de ingresar (salvo si la persona cerró la
 * sesión a propósito). En cada cambio de ruta se revalida la sesión con el API (con un
 * mínimo entre consultas), para que una cuenta desactivada o una sesión caducada lleven a
 * /login aunque la pantalla de destino todavía no consulte el API (CA-3, RN-3).
 */

import { useEffect, useRef } from 'react';
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useSesion } from '../../context/useSesion';
import { CargandoSesion, ErrorSesion } from './EstadoSesion';

export default function RutaProtegida() {
  const { usuario, cargando, errorCarga, salidaExplicita, reintentar, revalidar } = useSesion();
  const ubicacion = useLocation();
  const rutaAnterior = useRef<string | null>(null);

  useEffect(() => {
    if (usuario === null) {
      rutaAnterior.current = null;
      return;
    }
    // Al montar (justo tras ingresar o tras la consulta inicial) la sesión acaba de
    // confirmarse: se revalida a partir del siguiente cambio de ruta.
    if (rutaAnterior.current !== null && rutaAnterior.current !== ubicacion.pathname) {
      revalidar();
    }
    rutaAnterior.current = ubicacion.pathname;
  }, [ubicacion.pathname, usuario, revalidar]);

  // Mientras no se sabe si hay sesión no se decide nada: redirigir aquí haría parpadear
  // /login en cada recarga de una persona que sí tiene sesión.
  if (cargando) {
    return <CargandoSesion />;
  }

  // Sin red o con el servidor caído no se sabe si hay sesión: no se manda a /login.
  if (errorCarga !== null) {
    return <ErrorSesion error={errorCarga} onReintentar={reintentar} />;
  }

  if (usuario === null) {
    return (
      <Navigate to="/login" state={salidaExplicita ? null : { desde: ubicacion }} replace />
    );
  }

  return <Outlet />;
}
