/**
 * HU-047 — Filtros de selección múltiple: el estado, cómo se escribe en la URL y en la consulta
 * al API, y el texto del resumen. Funciones puras: las usan `FiltroMultiple`, `Chips` y cada
 * pantalla con filtros, para que todos funcionen igual.
 *
 * Convención (la misma del API, `apps/core/filtros.py`):
 *
 * - Varios valores: la clave repetida, `?ramo=1&ramo=2`. Al leer también se acepta `ramo=1,2`
 *   en los filtros de ids o de valores fijos (no en los de texto libre, como la ciudad).
 * - Excluir: la clave con el sufijo `_excluir`, `?ramo_excluir=3` («Todos menos…»).
 * - Sin valores: «Todos» (no se escribe nada).
 */

export const SUFIJO_EXCLUIR = '_excluir';

/** Lo elegido en un filtro: los valores y si se incluyen (lo normal) o se excluyen. */
export type Seleccion<T extends string | number = number> = {
  valores: T[];
  excluir: boolean;
};

export function todos<T extends string | number>(): Seleccion<T> {
  return { valores: [], excluir: false };
}

/** ¿El filtro restringe algo? (con «Todos» no). */
export function estaActiva(s: Seleccion<string | number>): boolean {
  return s.valores.length > 0;
}

/** Cuántos filtros activos hay entre los de una pantalla (para «Limpiar filtros»). */
export function contarActivos(...selecciones: Seleccion<string | number>[]): number {
  return selecciones.filter(estaActiva).length;
}

// --- lectura de la URL -----------------------------------------------------------------------

/** Convierte un texto de la URL en un valor válido, o `null` si no lo es. */
export type Lector<T> = (texto: string) => T | null;

/** Ids enteros positivos. */
export const id: Lector<number> = (texto) => {
  if (!/^\d+$/.test(texto)) return null;
  const n = Number(texto);
  return n > 0 && Number.isSafeInteger(n) ? n : null;
};

/** Valores de un conjunto fijo (estados, tipos, perfiles…). */
export function unoDe<T extends string>(permitidos: readonly T[]): Lector<T> {
  return (texto) => ((permitidos as readonly string[]).includes(texto) ? (texto as T) : null);
}

/** Texto libre no vacío (la ciudad): no se parte por comas. */
export const texto: Lector<string> = (t) => (t.trim() === '' ? null : t);

function valoresDe<T>(params: URLSearchParams, clave: string, leer: Lector<T>, comas: boolean): T[] {
  const crudos = params.getAll(clave).flatMap((v) => (comas ? v.split(',') : [v]));
  const vistos: T[] = [];
  for (const crudo of crudos) {
    const valor = leer(comas ? crudo.trim() : crudo);
    if (valor !== null && !vistos.includes(valor)) vistos.push(valor);
  }
  return vistos;
}

/**
 * Lee un filtro de la URL. Con `?ramo_excluir=…` el filtro queda en modo excluir; si no, se
 * incluyen los de `?ramo=…` (un único `?ramo=5`, como antes de HU-047, también vale).
 */
export function leerSeleccion<T extends string | number>(
  params: URLSearchParams,
  clave: string,
  leer: Lector<T>,
  { comas = leer !== texto }: { comas?: boolean } = {},
): Seleccion<T> {
  const excluidos = valoresDe(params, clave + SUFIJO_EXCLUIR, leer, comas);
  if (excluidos.length > 0) return { valores: excluidos, excluir: true };
  return { valores: valoresDe(params, clave, leer, comas), excluir: false };
}

/** Escribe el filtro en `params` (clave repetida), sin nada si es «Todos». */
export function escribirSeleccion<T extends string | number>(
  params: URLSearchParams,
  clave: string,
  s: Seleccion<T>,
): void {
  const destino = s.excluir ? clave + SUFIJO_EXCLUIR : clave;
  for (const v of s.valores) params.append(destino, String(v));
}

/** El filtro como parte de la consulta al API (`pedir(..., { query })`). */
export function enConsulta<T extends string | number>(
  clave: string,
  s: Seleccion<T>,
): Record<string, T[]> {
  if (s.valores.length === 0) return {};
  return { [s.excluir ? clave + SUFIJO_EXCLUIR : clave]: s.valores };
}

/** Clave estable de una selección, para las dependencias de `useConsulta`. */
export function claveDe(s: Seleccion<string | number>): string {
  return `${s.excluir ? '-' : '+'}${s.valores.join('|')}`;
}

// --- texto ------------------------------------------------------------------------------------

/** Minúsculas y sin tildes: «Bogotá» y «bogota» son lo mismo al buscar. */
export function normalizar(t: string): string {
  return t
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/\s+/g, ' ')
    .trim();
}

export type Opcion<T extends string | number = number> = {
  valor: T;
  etiqueta: string;
  /** Registros con esa opción, si el API lo da sin costo extra. */
  conteo?: number;
};

/** Las opciones `{id, nombre}` que devuelve el API, como opciones del filtro. */
export function comoOpciones(lista: { id: number; nombre: string; conteo?: number }[]): Opcion<number>[] {
  return lista.map((o) => ({ valor: o.id, etiqueta: o.nombre, conteo: o.conteo }));
}

/** Valores fijos (estados, tipos…) como opciones con su misma etiqueta. */
export function opcionesDeTextos<T extends string>(valores: readonly T[]): Opcion<T>[] {
  return valores.map((v) => ({ valor: v, etiqueta: v }));
}

/** Opciones cuya etiqueta contiene lo buscado (sin tildes ni mayúsculas). */
export function filtrarOpciones<T extends string | number>(opciones: Opcion<T>[], buscado: string): Opcion<T>[] {
  const termino = normalizar(buscado);
  if (termino === '') return opciones;
  return opciones.filter((o) => normalizar(o.etiqueta).includes(termino));
}

export type Textos = {
  /** «Todas las aseguradoras». */
  todos: string;
  /** «aseguradoras» (para «3 aseguradoras»). */
  plural: string;
};

/**
 * Texto del botón del filtro: «Todas las aseguradoras», «Allianz», «3 aseguradoras»,
 * «Todas menos Allianz» o «Todas menos 2».
 */
export function resumen<T extends string | number>(
  s: Seleccion<T>,
  opciones: Opcion<T>[],
  textos: Textos,
): string {
  if (s.valores.length === 0) return textos.todos;
  const etiquetaDe = (v: T) => opciones.find((o) => o.valor === v)?.etiqueta ?? String(v);
  const menos = textos.todos.split(' ')[0] === 'Todas' ? 'Todas menos' : 'Todos menos';
  if (s.excluir) {
    return s.valores.length === 1 ? `${menos} ${etiquetaDe(s.valores[0])}` : `${menos} ${s.valores.length}`;
  }
  return s.valores.length === 1 ? etiquetaDe(s.valores[0]) : `${s.valores.length} ${textos.plural}`;
}

/**
 * Normaliza lo elegido: incluir todas las opciones es lo mismo que «Todos» (no restringe y no
 * ensucia la URL). Excluirlas todas sí se respeta (deja la lista vacía). Con una sola opción,
 * elegirla es una decisión explícita y se respeta.
 */
export function normalizarSeleccion<T extends string | number>(
  s: Seleccion<T>,
  opciones: Opcion<T>[],
): Seleccion<T> {
  if (s.valores.length === 0) return todos();
  if (!s.excluir && opciones.length > 1 && opciones.every((o) => s.valores.includes(o.valor))) {
    return todos();
  }
  return s;
}

// --- chips de estado --------------------------------------------------------------------------

/**
 * Chips de estado de selección múltiple (patrón único de HU-047): «Todos» deja la lista vacía;
 * cualquier otro chip se suma o se quita; si no queda ninguno, vuelve a «Todos».
 */
export function alternarChip<T extends string>(actuales: T[], clave: string, claveTodos: string): T[] {
  if (clave === claveTodos) return [];
  const valor = clave as T;
  return actuales.includes(valor) ? actuales.filter((v) => v !== valor) : [...actuales, valor];
}
