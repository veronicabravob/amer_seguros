/**
 * Contexto de la búsqueda global y su hook.
 *
 * Vive aparte de `SearchContext.tsx` para que ese archivo exporte sólo el proveedor
 * (requisito de Fast Refresh, regla `only-export-components`).
 */

import { createContext, useContext } from 'react';

export interface SearchContextValue {
  search: string;
  setSearch: (value: string) => void;
}

export const SearchContext = createContext<SearchContextValue | null>(null);

/** Search bound to the topbar input; used to filter the Pólizas listing, as in the original prototype. */
export function useGlobalSearch() {
  const ctx = useContext(SearchContext);
  if (!ctx) throw new Error('useGlobalSearch must be used within SearchProvider');
  return ctx;
}
