/**
 * Selección múltiple de los listados (HU-024, design D1 y D6).
 *
 * Funciones puras: la selección es un conjunto de ids inmutable. `useSeleccion` las envuelve en
 * estado de React.
 */

export type Seleccion = ReadonlySet<number>;

/** Cómo se nombran los registros de un listado en los textos de la selección. */
export type Sustantivo = { singular: string; plural: string; femenino: boolean };

export const POLIZAS: Sustantivo = { singular: 'póliza', plural: 'pólizas', femenino: true };
export const CLIENTES: Sustantivo = { singular: 'cliente', plural: 'clientes', femenino: false };

export const VACIA: Seleccion = new Set<number>();

/** Marca o desmarca un id. */
export function alternar(sel: Seleccion, id: number): Seleccion {
  const siguiente = new Set(sel);
  if (siguiente.has(id)) siguiente.delete(id);
  else siguiente.add(id);
  return siguiente;
}

/** CA-2: todos los ids visibles (la página del filtro actual) y sólo esos. */
export function marcarTodas(ids: readonly number[]): Seleccion {
  return new Set(ids);
}

/** ¿Están marcados todos los ids visibles? Con la página vacía, no. */
export function todasMarcadas(sel: Seleccion, ids: readonly number[]): boolean {
  return ids.length > 0 && ids.every((id) => sel.has(id));
}

/** Los ids marcados, en el orden en que aparecen en el listado (los ajenos al final). */
export function idsSeleccionados(sel: Seleccion, orden: readonly number[] = []): number[] {
  const visibles = orden.filter((id) => sel.has(id));
  const resto = [...sel].filter((id) => !orden.includes(id));
  return [...visibles, ...resto];
}

/** "3 seleccionadas" / "1 seleccionado". */
export function textoSeleccion(n: number, s: Sustantivo): string {
  const raiz = s.femenino ? 'seleccionada' : 'seleccionado';
  return `${n} ${n === 1 ? raiz : `${raiz}s`}`;
}

/** "1 póliza" / "3 pólizas". */
export function cantidad(n: number, s: Sustantivo): string {
  return `${n} ${n === 1 ? s.singular : s.plural}`;
}

export type ResultadoRegistro = { id: number; ok: boolean; motivo: string | null };

export type Fallo = { id: number; nombre: string; motivo: string };

/**
 * CA-5: resume el resultado de un lote para la pantalla. `nombreDe` da el texto del registro
 * (número de póliza, nombre del cliente); sin él se muestra `#id`.
 */
export function resumirResultado(
  resultados: readonly ResultadoRegistro[],
  s: Sustantivo,
  nombreDe: (id: number) => string | undefined = () => undefined,
): { procesados: number; fallidos: number; texto: string; fallos: Fallo[] } {
  const fallos = resultados
    .filter((r) => !r.ok)
    .map((r) => ({ id: r.id, nombre: nombreDe(r.id) ?? `#${r.id}`, motivo: r.motivo ?? 'Sin motivo' }));
  const procesados = resultados.length - fallos.length;
  const participio = s.femenino ? 'procesada' : 'procesado';
  const plural = (n: number) => (n === 1 ? participio : `${participio}s`);
  const texto =
    fallos.length === 0
      ? `${cantidad(procesados, s)} ${plural(procesados)}`
      : `${procesados} ${plural(procesados)} · ${fallos.length} no ${plural(fallos.length)}`;
  return { procesados, fallidos: fallos.length, texto, fallos };
}

/** HU-025 (D8): "Se exportarán 12 pólizas del filtro actual" / "… la póliza seleccionada". */
export function textoAlcance(n: number, s: Sustantivo, seleccion: boolean): string {
  if (seleccion) {
    if (n === 1) return `Se exportará ${s.femenino ? 'la' : 'el'} ${s.singular} ${s.femenino ? 'seleccionada' : 'seleccionado'}`;
    return `Se exportarán ${s.femenino ? 'las' : 'los'} ${n} ${s.plural} ${s.femenino ? 'seleccionadas' : 'seleccionados'}`;
  }
  return `Se exportará${n === 1 ? '' : 'n'} ${cantidad(n, s)} del filtro actual`;
}
