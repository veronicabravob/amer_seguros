/** HU-047 (corrección): ubicación del panel del filtro múltiple. */

/** Margen mínimo entre el panel y el borde de la ventana. */
const MARGEN = 12;
/** En pantallas angostas el panel es una hoja inferior (CSS) y no se ubica a mano. */
export const MOVIL = '(max-width: 720px)';

/**
 * Ubica el panel junto al botón, en coordenadas de la ventana (`position: fixed`), para que
 * ningún contenedor con scroll ni el menú lateral lo recorte: se alinea al borde izquierdo del
 * botón y, si no cabe a la derecha, al borde derecho; si no cabe abajo y sí arriba, se abre hacia
 * arriba. Devuelve `null` en móvil.
 */
export function ubicarPanel(
  boton: { left: number; right: number; top: number; bottom: number },
  panel: { ancho: number; alto: number },
  ventana: { ancho: number; alto: number },
): { left: number; top: number; maxHeight: number } {
  let left = boton.left;
  if (left + panel.ancho > ventana.ancho - MARGEN) left = boton.right - panel.ancho;
  left = Math.max(MARGEN, Math.min(left, ventana.ancho - MARGEN - panel.ancho));
  const abajo = ventana.alto - MARGEN - (boton.bottom + 6);
  const arriba = boton.top - 6 - MARGEN;
  if (panel.alto > abajo && arriba > abajo) {
    const alto = Math.min(panel.alto, arriba);
    return { left, top: boton.top - 6 - alto, maxHeight: arriba };
  }
  return { left, top: boton.bottom + 6, maxHeight: abajo };
}
