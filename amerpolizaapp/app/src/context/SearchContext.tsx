import { useMemo, useState, type ReactNode } from 'react';
import { SearchContext } from './useGlobalSearch';

export function SearchProvider({ children }: { children: ReactNode }) {
  const [search, setSearch] = useState('');
  const value = useMemo(() => ({ search, setSearch }), [search]);
  return <SearchContext.Provider value={value}>{children}</SearchContext.Provider>;
}
