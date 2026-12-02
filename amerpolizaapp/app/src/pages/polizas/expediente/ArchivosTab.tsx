/**
 * HU-028 — pestaña "Archivos" del detalle de la póliza (tabla común en `ArchivosAdjuntos`).
 * HU-032: con el tipo de documento (Póliza, Tarjeta de propiedad, Cédula u Otro).
 * HU-052: con el nombre del documento (obligatorio en «Otro»), que se puede cambiar después.
 */

import ArchivosAdjuntos, { type FuenteAdjuntos } from '../../../components/archivos/ArchivosAdjuntos';
import { TIPOS_DOCUMENTO_POLIZA } from '../../../api/documentos';
import {
  eliminarArchivo,
  listarArchivos,
  renombrarArchivo,
  subirArchivo,
  urlDescarga,
  type ArchivoPoliza,
} from '../../../api/expediente';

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
    subir: (archivo, tipoDocumento, descripcion) => subirArchivo(polizaId, archivo, tipoDocumento, descripcion),
    eliminar: (archivo) => eliminarArchivo(archivo.id),
    urlDescarga: (archivo) => urlDescarga(archivo.id),
    renombrar: (archivo, descripcion) => renombrarArchivo(archivo.id, descripcion),
  };
  return (
    <ArchivosAdjuntos
      fuente={fuente}
      titulo="Archivos de la póliza"
      vacio="Esta póliza no tiene archivos"
      donde="la póliza"
      puedeEditar={puedeEditar}
      alCambiar={alCambiar}
      tipos={TIPOS_DOCUMENTO_POLIZA}
      conDescripcion
    />
  );
}
