import { useSearchParams } from 'react-router-dom';
import { escribirSeleccion, id, leerSeleccion, type Seleccion } from './seleccion';

/**
 * HU-047 — Un filtro de ids y la página de un listado sencillo, en la URL con la convención común
 * (`?aseguradora=1&aseguradora=2&pagina=2`). Cambiar el filtro vuelve a la página 1.
 */
export function useSeleccionEnUrl(clave: string) {
  const [params, setParams] = useSearchParams();
  const seleccion = leerSeleccion(params, clave, id);
  const pagina = id(params.get('pagina') ?? '') ?? 1;

  function escribir(s: Seleccion, p: number) {
    const siguiente = new URLSearchParams();
    escribirSeleccion(siguiente, clave, s);
    if (p > 1) siguiente.set('pagina', String(p));
    setParams(siguiente, { replace: true });
  }

  return {
    seleccion,
    pagina,
    setSeleccion: (s: Seleccion) => escribir(s, 1),
    setPagina: (p: number) => escribir(seleccion, p),
  };
}
