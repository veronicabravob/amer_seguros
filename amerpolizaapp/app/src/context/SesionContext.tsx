/**
 * Estado de la sesión en la SPA.
 *
 * El token vive en una cookie HttpOnly, así que el JavaScript no puede leerlo: la única
 * forma de saber si hay sesión es preguntárselo al backend con GET /api/auth/me. Mientras
 * esa consulta está en vuelo, `cargando` es true y nadie debe decidir redirecciones (si no,
 * se vería un parpadeo hacia /login en cada recarga).
 *
 * Como casi todas las pantallas todavía muestran datos de ejemplo, navegar por el menú no
 * toca el API; por eso la sesión se revalida al cambiar de ruta (RutaProtegida), al volver
 * a la pestaña o a la ventana, y al restaurar la página desde la caché de ida y vuelta del
 * navegador. Así una cuenta desactivada o una sesión caducada se notan enseguida.
 */

import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { alPerderLaSesion, ApiError } from '../api/client';
import { vaciarCache } from '../api/cache';
import { login as loginApi, logout as logoutApi, me, type UsuarioSesion } from '../api/sesion';
import { MINIMO_ENTRE_REVALIDACIONES_MS, SesionCtx, type Sesion } from './useSesion';

function mismoUsuario(a: UsuarioSesion | null, b: UsuarioSesion | null): boolean {
  return JSON.stringify(a) === JSON.stringify(b);
}

export function SesionProvider({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<UsuarioSesion | null>(null);
  const [cargando, setCargando] = useState(true);
  const [errorCarga, setErrorCarga] = useState<ApiError | null>(null);
  const [salidaExplicita, setSalidaExplicita] = useState(false);
  const [intentoCarga, setIntentoCarga] = useState(0);

  // Cada ingreso, cierre o pérdida de sesión abre una "época" nueva: una revalidación que
  // estaba en vuelo de la época anterior no debe resucitar la sesión.
  const epoca = useRef(0);
  const ultimaRevalidacion = useRef(0);
  const revalidando = useRef(false);

  useEffect(() => {
    let vigente = true;
    const control = new AbortController();
    setCargando(true);
    setErrorCarga(null);

    me({ signal: control.signal })
      .then((datos) => {
        if (vigente) setUsuario(datos);
      })
      .catch((fallo: unknown) => {
        if (!vigente) return;
        setUsuario(null);
        // Sólo un 401 significa "no hay sesión". Sin red o con el servidor caído no se
        // sabe: mandar a /login sería engañoso y haría perder la ruta.
        if (!(fallo instanceof ApiError && fallo.sinSesion)) {
          setErrorCarga(
            fallo instanceof ApiError
              ? fallo
              : new ApiError(0, {
                  codigo: 'sin_conexion',
                  mensaje: 'No se pudo conectar con el servidor',
                }),
          );
        }
      })
      .finally(() => {
        if (vigente) setCargando(false);
      });

    return () => {
      vigente = false;
      control.abort();
    };
  }, [intentoCarga]);

  // Cualquier 401 del API (sesión caducada o cuenta desactivada) vacía la sesión; de la
  // redirección se encarga RutaProtegida al quedarse sin usuario.
  useEffect(
    () =>
      alPerderLaSesion(() => {
        epoca.current += 1;
        setSalidaExplicita(false);
        setUsuario(null);
      }),
    [],
  );

  const revalidar = useCallback((opciones: { forzar?: boolean } = {}) => {
    const ahora = Date.now();
    if (revalidando.current) return;
    if (!opciones.forzar && ahora - ultimaRevalidacion.current < MINIMO_ENTRE_REVALIDACIONES_MS) {
      return;
    }
    revalidando.current = true;
    ultimaRevalidacion.current = ahora;
    const epocaDeLaConsulta = epoca.current;

    // Con `avisarSiNoHaySesion` un 401 dispara alPerderLaSesion, que vacía la sesión.
    me({ avisarSiNoHaySesion: true })
      .then((datos) => {
        if (epoca.current !== epocaDeLaConsulta) return;
        // Los datos pueden haber cambiado (rol, sede): se refrescan sin re-pintar si no.
        setUsuario((actual) => (actual === null || mismoUsuario(actual, datos) ? actual : datos));
      })
      .catch(() => {
        // Sin red o servidor caído: se sigue navegando; la próxima revalidación lo dirá.
      })
      .finally(() => {
        revalidando.current = false;
      });
  }, []);

  const hayUsuario = usuario !== null;

  // Volver a la pestaña o a la ventana, o restaurar la página desde la caché de ida y
  // vuelta (bfcache) tras cerrar sesión en otra pantalla.
  useEffect(() => {
    if (!hayUsuario) return;

    const alCambiarVisibilidad = () => {
      if (document.visibilityState === 'visible') revalidar();
    };
    const alEnfocar = () => revalidar();
    const alMostrar = (evento: PageTransitionEvent) => {
      if (evento.persisted) revalidar({ forzar: true });
    };

    document.addEventListener('visibilitychange', alCambiarVisibilidad);
    window.addEventListener('focus', alEnfocar);
    window.addEventListener('pageshow', alMostrar);
    return () => {
      document.removeEventListener('visibilitychange', alCambiarVisibilidad);
      window.removeEventListener('focus', alEnfocar);
      window.removeEventListener('pageshow', alMostrar);
    };
  }, [hayUsuario, revalidar]);

  const ingresar = useCallback(async (correo: string, password: string) => {
    const { usuario: datos } = await loginApi(correo, password);
    epoca.current += 1;
    setSalidaExplicita(false);
    setErrorCarga(null);
    setUsuario(datos);
    return datos;
  }, []);

  const cerrarSesion = useCallback(async () => {
    try {
      await logoutApi();
    } catch {
      // Aunque la llamada falle (sin red, token ya caducado), en este navegador la sesión
      // se da por terminada: propagar el error sólo dejaría al usuario atrapado en una
      // pantalla sin sesión.
    }
    epoca.current += 1;
    // HU-047: las opciones de filtros en caché dependen de quién está conectado.
    vaciarCache();
    setSalidaExplicita(true);
    setUsuario(null);
  }, []);

  const reintentar = useCallback(() => setIntentoCarga((n) => n + 1), []);

  const valor = useMemo<Sesion>(
    () => ({
      usuario,
      cargando,
      errorCarga,
      salidaExplicita,
      ingresar,
      cerrarSesion,
      reintentar,
      revalidar,
    }),
    [usuario, cargando, errorCarga, salidaExplicita, ingresar, cerrarSesion, reintentar, revalidar],
  );

  return <SesionCtx.Provider value={valor}>{children}</SesionCtx.Provider>;
}
