/** HU-031 — archivos de la ficha del cliente (mismas reglas que los de la póliza, HU-028). */

import { pedir, URL_API } from './client';

export type TipoDocumentoArchivo = 'cedula' | 'rut' | 'camara_comercio' | 'autorizacion_datos' | 'otro';

/** CA-6: lista fija; el backend rechaza cualquier otro valor. */
export const TIPOS_DOCUMENTO_ARCHIVO: readonly { valor: TipoDocumentoArchivo; etiqueta: string }[] = [
  { valor: 'cedula', etiqueta: 'Cédula' },
  { valor: 'rut', etiqueta: 'RUT' },
  { valor: 'camara_comercio', etiqueta: 'Cámara de comercio' },
  { valor: 'autorizacion_datos', etiqueta: 'Autorización de datos' },
  { valor: 'otro', etiqueta: 'Otro' },
];

export type ArchivoCliente = {
  id: number;
  nombre: string;
  tamano: number;
  tipo_contenido: string;
  tipo_documento: TipoDocumentoArchivo | null;
  tipo_documento_texto: string | null;
  subido_por: string | null;
  subido_en: string;
};

export function listarArchivosCliente(clienteId: number, signal?: AbortSignal): Promise<ArchivoCliente[]> {
  return pedir<ArchivoCliente[]>(`/clientes/${clienteId}/archivos`, { signal });
}

/** Multipart con `archivo` y, si se eligió, `tipo_documento`. */
export function subirArchivoCliente(clienteId: number, archivo: File, tipoDocumento = ''): Promise<ArchivoCliente> {
  const formulario = new FormData();
  formulario.append('archivo', archivo);
  if (tipoDocumento !== '') formulario.append('tipo_documento', tipoDocumento);
  return pedir<ArchivoCliente>(`/clientes/${clienteId}/archivos`, { metodo: 'POST', cuerpo: formulario });
}

export function eliminarArchivoCliente(clienteId: number, archivoId: number): Promise<void> {
  return pedir<void>(`/clientes/${clienteId}/archivos/${archivoId}`, { metodo: 'DELETE' });
}

/** CA-4: el endpoint autenticado de descarga (la cookie de sesión viaja en el mismo origen). */
export function urlDescargaCliente(clienteId: number, archivoId: number): string {
  return `${URL_API}/clientes/${clienteId}/archivos/${archivoId}/descarga`;
}
