/**
 * Hook común para leer datos del API desde una pantalla.
 *
 * Expone carga / error / datos, cancela la petición en vuelo con un AbortController al
 * desmontar o cuando cambian las dependencias (así una respuesta vieja nunca pisa a una
 * nueva) y ofrece `recargar` para el botón "Reintentar".
 *
 * ```tsx
 * const { datos, error, cargando, recargar } = useConsulta(
 *   (signal) => pedir<Poliza[]>('/polizas', { query: { estado }, signal }),
 *   [estado],
 * );
 * ```
 */

import { useCallback, useEffect, useState, type DependencyList } from 'react';
import { ApiError, esCancelacion } from './client';

export type EstadoConsulta<T> = {
  datos: T | null;
  error: ApiError | null;
  cargando: boolean;
  /** Repite la consulta con las mismas dependencias. */
  recargar: () => void;
};

export type OpcionesConsulta = {
  /** `false` para no consultar todavía (p. ej. falta un filtro obligatorio). */
  activa?: boolean;
};

function comoApiError(fallo: unknown): ApiError {
  if (fallo instanceof ApiError) return fallo;
  return new ApiError(0, {
    codigo: 'error_desconocido',
    mensaje: fallo instanceof Error ? fallo.message : 'No se pudo completar la operación',
  });
}

export function useConsulta<T>(
  consultar: (signal: AbortSignal) => Promise<T>,
  deps: DependencyList,
  opciones: OpcionesConsulta = {},
): EstadoConsulta<T> {
  const { activa = true } = opciones;
  const [datos, setDatos] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [cargando, setCargando] = useState(activa);
  const [intento, setIntento] = useState(0);

  useEffect(() => {
    if (!activa) {
      setCargando(false);
      return;
    }
    const control = new AbortController();
    setCargando(true);
    setError(null);

    consultar(control.signal)
      .then((resultado) => {
        if (control.signal.aborted) return;
        setDatos(resultado);
        setCargando(false);
      })
      .catch((fallo: unknown) => {
        if (control.signal.aborted || esCancelacion(fallo)) return;
        setError(comoApiError(fallo));
        setCargando(false);
      });

    return () => control.abort();
    // `consultar` suele ser una función en línea: las dependencias reales son `deps`.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, activa, intento]);

  const recargar = useCallback(() => setIntento((n) => n + 1), []);

  return { datos, error, cargando, recargar };
}
