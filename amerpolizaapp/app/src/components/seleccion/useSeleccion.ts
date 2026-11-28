/**
 * Estado de la selección múltiple, del aviso de pérdida (RN-1) y de la acción por lote
 * (CA-4, CA-5) de los listados (HU-024, design D2 y D6).
 */

import { useCallback, useMemo, useState } from 'react';
import { ApiError } from '../../api/client';
import { ejecutarLote, type ModuloLote, type ResultadoLote } from '../../api/lotes';
import {
  VACIA,
  alternar as alternarId,
  idsSeleccionados,
  marcarTodas,
  todasMarcadas,
  type Seleccion,
} from '../../data/seleccion';

/** Selección sobre los ids visibles del listado. */
export function useSeleccion(idsVisibles: readonly number[]) {
  const [sel, setSel] = useState<Seleccion>(VACIA);
  const limpiar = useCallback(() => setSel(VACIA), []);
  return {
    sel,
    cantidad: sel.size,
    /** CA-2: todas las filas visibles (la página del filtro actual) están marcadas. */
    todas: todasMarcadas(sel, idsVisibles),
    marcada: (id: number) => sel.has(id),
    alternar: (id: number) => setSel((s) => alternarId(s, id)),
    /** Casilla del encabezado: marca la página visible o vacía la selección. */
    marcarPagina: (marcar: boolean) => setSel(marcar ? marcarTodas(idsVisibles) : VACIA),
    limpiar,
    ids: () => idsSeleccionados(sel, idsVisibles),
  };
}

/**
 * RN-1: con registros seleccionados, `proteger(cambio)` no aplica el cambio de filtro o de página
 * hasta que el usuario confirme que acepta perder la selección.
 */
export function useAvisoSeleccion(cantidad: number, limpiar: () => void) {
  const [pendiente, setPendiente] = useState<(() => void) | null>(null);

  const proteger = useCallback(
    (cambio: () => void) => {
      if (cantidad === 0) {
        cambio();
        return;
      }
      // Se guarda la función envuelta: `setState(fn)` la llamaría como actualizador.
      setPendiente(() => cambio);
    },
    [cantidad],
  );

  return {
    proteger,
    abierto: pendiente !== null,
    seguir: () => {
      pendiente?.();
      limpiar();
      setPendiente(null);
    },
    conservar: () => setPendiente(null),
  };
}

/** Una acción por lote que la página ofrece en la barra (HU-024 D6). */
export type AccionDeLote = {
  clave: string;
  etiqueta: string;
  /** Texto adicional de la confirmación (qué va a pasar exactamente). */
  descripcion?: string;
};

/** Confirmación → petición → resultado de una acción por lote (CA-4, CA-5). */
export function useLote(modulo: ModuloLote, alTerminar?: () => void) {
  const [accion, setAccion] = useState<AccionDeLote | null>(null);
  const [ids, setIds] = useState<number[]>([]);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [resultado, setResultado] = useState<ResultadoLote | null>(null);

  const pedirConfirmacion = useCallback((a: AccionDeLote, seleccion: number[]) => {
    setAccion(a);
    setIds(seleccion);
    setError(null);
  }, []);

  const cancelar = useCallback(() => {
    if (!enviando) setAccion(null);
  }, [enviando]);

  const confirmar = useCallback(async () => {
    if (accion === null) return;
    setEnviando(true);
    setError(null);
    try {
      const r = await ejecutarLote(modulo, accion.clave, ids);
      setResultado(r);
      setAccion(null);
      alTerminar?.();
    } catch (fallo) {
      setError(fallo instanceof ApiError ? fallo.message : 'No se pudo completar la acción');
    } finally {
      setEnviando(false);
    }
  }, [accion, ids, modulo, alTerminar]);

  const cerrarResultado = useCallback(() => setResultado(null), []);

  return useMemo(
    () => ({
      accion,
      cantidad: ids.length,
      enviando,
      error,
      resultado,
      pedirConfirmacion,
      cancelar,
      confirmar,
      cerrarResultado,
    }),
    [accion, ids.length, enviando, error, resultado, pedirConfirmacion, cancelar, confirmar, cerrarResultado],
  );
}
