/**
 * HU-003 RN-1 (design D3): el texto de la búsqueda global que de verdad se aplica.
 *
 * Devuelve lo escrito tras `retardo` ms sin cambios, si tiene al menos `MINIMO_BUSQUEDA`
 * caracteres (sin contar espacios de los extremos); si no, `''`. Así el listado no consulta el
 * API en cada tecla ni con una sola letra.
 */

import { useEffect, useState } from 'react';

export const RETARDO_BUSQUEDA_MS = 300;
export const MINIMO_BUSQUEDA = 2;

/** El texto que se aplica para un texto escrito (sin el retardo). */
export function textoAplicable(texto: string): string {
  const limpio = texto.trim();
  return limpio.length >= MINIMO_BUSQUEDA ? limpio : '';
}

export function useBusquedaAplicada(texto: string, retardo = RETARDO_BUSQUEDA_MS): string {
  const [aplicada, setAplicada] = useState(() => textoAplicable(texto));

  useEffect(() => {
    const temporizador = setTimeout(() => setAplicada(textoAplicable(texto)), retardo);
    return () => clearTimeout(temporizador);
  }, [texto, retardo]);

  return aplicada;
}
