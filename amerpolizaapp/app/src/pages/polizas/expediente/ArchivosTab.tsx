/** HU-028 — pestaña "Archivos" del detalle de la póliza (tabla común en `ArchivosAdjuntos`). */

import ArchivosAdjuntos, { type FuenteAdjuntos } from '../../../components/archivos/ArchivosAdjuntos';
import { eliminarArchivo, listarArchivos, subirArchivo, urlDescarga, type ArchivoPoliza } from '../../../api/expediente';

type Props = {
  polizaId: number;
  /** HU-028 D4: cargar y eliminar exigen poder editar la póliza. */
  puedeEditar: boolean;
  /** Tras cargar o eliminar: recargar el detalle (contador). */
  alCambiar: () => void;
};

export default function ArchivosTab({ polizaId, puedeEditar, alCambiar }: Props) {
  const fuente: FuenteAdjuntos<ArchivoPoliza> = {
    clave: `poliza-${polizaId}`,
    listar: (signal) => listarArchivos(polizaId, signal),
    subir: (archivo) => subirArchivo(polizaId, archivo),
    eliminar: (archivo) => eliminarArchivo(archivo.id),
    urlDescarga: (archivo) => urlDescarga(archivo.id),
  };
  return (
    <ArchivosAdjuntos
      fuente={fuente}
      titulo="Archivos de la póliza"
      vacio="Esta póliza no tiene archivos"
      donde="la póliza"
      puedeEditar={puedeEditar}
      alCambiar={alCambiar}
    />
  );
}
