import type { Cobertura, EntradaCatalogo } from '../../api/parametros';
import CatalogoSimple from './CatalogoSimple';

export default function CoberturasPage() {
  return (
    <CatalogoSimple<Cobertura, EntradaCatalogo>
      recurso="coberturas"
      prefijo="cobertura"
      titulo="Coberturas"
      subtitulo="Amparos disponibles por ramo"
      textoCrear="Crear cobertura"
      tituloCrear="Crear cobertura"
      tituloEditar="Editar cobertura"
      buscarPlaceholder="Buscar cobertura…"
      nombrePlaceholder="Ej. Incendio y/o rayo, Asistencia en viaje…"
      plural="coberturas"
      entradaVacia={{ nombre: '' }}
      aEntrada={(c) => ({ nombre: c.nombre })}
    />
  );
}
