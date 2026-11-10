import type { EntradaCatalogo, TipoAfiliacion } from '../../api/parametros';
import CatalogoSimple from './CatalogoSimple';

export default function AfiliacionPage() {
  return (
    <CatalogoSimple<TipoAfiliacion, EntradaCatalogo>
      recurso="tipos-afiliacion"
      prefijo="tipo-afiliacion"
      titulo="Tipos de afiliación"
      subtitulo="Categorías de vinculación de clientes"
      textoCrear="Crear tipo de afiliación"
      tituloCrear="Crear tipo de afiliación"
      tituloEditar="Editar tipo de afiliación"
      buscarPlaceholder="Buscar tipo de afiliación…"
      nombrePlaceholder="Ej. Titular, Cónyuge, Hijo(a)…"
      plural="tipos de afiliación"
      entradaVacia={{ nombre: '' }}
      aEntrada={(t) => ({ nombre: t.nombre })}
    />
  );
}
