/**
 * HU-047 — Caché en memoria para las opciones de los filtros que salen de catálogos pequeños
 * (aseguradoras, ramos, vendedores…): se piden una vez y se reutilizan entre pantallas y
 * recargas de filtros durante `VIGENCIA_MS`. Una petición cancelada o fallida no queda en caché.
 */

export const VIGENCIA_MS = 5 * 60 * 1000;

type Entrada = { promesa: Promise<unknown>; hasta: number };

const entradas = new Map<string, Entrada>();

export function enCache<T>(clave: string, pedir: () => Promise<T>, ahora: () => number = Date.now): Promise<T> {
  const guardada = entradas.get(clave);
  if (guardada !== undefined && guardada.hasta > ahora()) return guardada.promesa as Promise<T>;
  const promesa = pedir();
  entradas.set(clave, { promesa, hasta: ahora() + VIGENCIA_MS });
  promesa.catch(() => {
    if (entradas.get(clave)?.promesa === promesa) entradas.delete(clave);
  });
  return promesa;
}

/** Olvida todo (al cerrar sesión o en las pruebas). */
export function vaciarCache(): void {
  entradas.clear();
}
