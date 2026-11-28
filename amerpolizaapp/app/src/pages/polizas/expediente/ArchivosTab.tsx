/** HU-028 — pestaña "Archivos" del detalle de la póliza. */

import { useRef, useState } from 'react';
import { haceCuanto } from '../../../api/clientes';
import {
  eliminarArchivo,
  FORMATOS_ARCHIVO,
  listarArchivos,
  subirArchivo,
  tamanoLegible,
  TAMANO_MAXIMO_ARCHIVO,
  urlDescarga,
  validarArchivo,
  type ArchivoPoliza,
} from '../../../api/expediente';
import { useConsulta } from '../../../api/useConsulta';
import Modal from '../../../components/ui/Modal';
import { AvisoError, EncabezadoPestana } from './comun';

type Props = {
  polizaId: number;
  /** HU-028 D4: cargar y eliminar exigen poder editar la póliza. */
  puedeEditar: boolean;
  /** Tras cargar o eliminar: recargar el detalle (contador). */
  alCambiar: () => void;
};

export default function ArchivosTab({ polizaId, puedeEditar, alCambiar }: Props) {
  const archivos = useConsulta((signal) => listarArchivos(polizaId, signal), [polizaId]);
  const entrada = useRef<HTMLInputElement>(null);
  const [error, setError] = useState<string | null>(null);
  const [subiendo, setSubiendo] = useState(false);
  const [porEliminar, setPorEliminar] = useState<ArchivoPoliza | null>(null);
  const [errorEliminar, setErrorEliminar] = useState<string | null>(null);

  async function cargar(archivo: File | undefined) {
    if (archivo === undefined) return;
    setError(null);
    // La validación de la pantalla es una ayuda: la que cuenta es la del backend (D3).
    const aviso = validarArchivo(archivo);
    if (aviso !== null) {
      setError(aviso);
      if (entrada.current) entrada.current.value = '';
      return;
    }
    setSubiendo(true);
    try {
      await subirArchivo(polizaId, archivo);
      archivos.recargar();
      alCambiar();
    } catch (fallo) {
      setError(fallo instanceof Error ? fallo.message : 'No se pudo cargar el archivo');
    } finally {
      setSubiendo(false);
      if (entrada.current) entrada.current.value = '';
    }
  }

  async function confirmarEliminar() {
    if (porEliminar === null) return;
    setErrorEliminar(null);
    try {
      await eliminarArchivo(porEliminar.id);
      setPorEliminar(null);
      archivos.recargar();
      alCambiar();
    } catch (fallo) {
      setErrorEliminar(fallo instanceof Error ? fallo.message : 'No se pudo eliminar el archivo');
    }
  }

  return (
    <div className="card" data-testid="archivos">
      <EncabezadoPestana titulo="Archivos de la póliza">
        {puedeEditar && (
          <>
            <input
              ref={entrada}
              id="archivo-carga"
              type="file"
              accept={FORMATOS_ARCHIVO.accept}
              onChange={(ev) => cargar(ev.target.files?.[0])}
              style={{ display: 'none' }}
              aria-label="Archivo a cargar"
              data-testid="archivo-carga"
            />
            <button
              className="btn btn-pri btn-sm"
              type="button"
              disabled={subiendo}
              onClick={() => entrada.current?.click()}
              aria-describedby="archivos-formatos"
              data-testid="btn-cargar-archivo"
            >
              {subiendo ? 'Cargando…' : 'Cargar archivo'}
            </button>
          </>
        )}
      </EncabezadoPestana>
      {puedeEditar && (
        <p className="hint" id="archivos-formatos" style={{ margin: '10px 18px 0' }}>
          {FORMATOS_ARCHIVO.texto} · máximo {tamanoLegible(TAMANO_MAXIMO_ARCHIVO)} por archivo
        </p>
      )}
      {error !== null && (
        <div style={{ margin: '10px 18px 0' }}>
          <AvisoError mensaje={error} testid="archivo-error" />
        </div>
      )}
      {archivos.error !== null ? (
        <div className="empty">{archivos.error.message}</div>
      ) : archivos.datos === null ? (
        <div className="empty">Cargando archivos…</div>
      ) : archivos.datos.length === 0 ? (
        <div className="empty" data-testid="archivos-vacio">Esta póliza no tiene archivos</div>
      ) : (
        <div className="tblwrap">
          <table className="tbl">
            <thead>
              <tr>
                <th>Nombre</th>
                <th>Tamaño</th>
                <th>Subido por</th>
                <th>Fecha</th>
                <th aria-label="Acciones" />
              </tr>
            </thead>
            <tbody>
              {archivos.datos.map((a) => (
                <tr key={a.id} className="prow" data-testid="archivo-fila">
                  <td style={{ fontWeight: 600 }} data-testid="archivo-nombre">{a.nombre}</td>
                  <td data-testid="archivo-tamano">{tamanoLegible(a.tamano)}</td>
                  <td data-testid="archivo-autor">{a.subido_por ?? '—'}</td>
                  <td data-testid="archivo-fecha">{haceCuanto(a.subido_en)}</td>
                  <td>
                    <div className="rowact" style={{ opacity: 1 }}>
                      <a
                        className="actbtn"
                        href={urlDescarga(a.id)}
                        download={a.nombre}
                        aria-label={`Descargar ${a.nombre}`}
                        title="Descargar"
                        data-testid="archivo-descargar"
                      >
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                          <path d="M12 3v12M7 10l5 5 5-5M5 21h14" />
                        </svg>
                      </a>
                      {puedeEditar && (
                        <button
                          className="actbtn"
                          type="button"
                          aria-label={`Eliminar ${a.nombre}`}
                          title="Eliminar"
                          onClick={() => {
                            setErrorEliminar(null);
                            setPorEliminar(a);
                          }}
                          data-testid="archivo-eliminar"
                        >
                          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6" />
                          </svg>
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {porEliminar !== null && (
        <Modal title={`Eliminar ${porEliminar.nombre}`} onClose={() => setPorEliminar(null)}>
          {errorEliminar !== null && <AvisoError mensaje={errorEliminar} testid="archivo-eliminar-error" />}
          <p style={{ fontSize: 13.5, color: 'var(--ink2)' }}>
            ¿Eliminar <b>{porEliminar.nombre}</b>? Deja de verse en la póliza, pero se conserva para auditoría.
          </p>
          <div style={{ display: 'flex', gap: 10, marginTop: 8 }}>
            <button className="btn" style={{ flex: 1 }} type="button" onClick={() => setPorEliminar(null)}>
              Cancelar
            </button>
            <button
              className="btn btn-pri"
              style={{ flex: 2, justifyContent: 'center' }}
              type="button"
              onClick={confirmarEliminar}
              data-testid="btn-confirmar-eliminar-archivo"
            >
              Eliminar
            </button>
          </div>
        </Modal>
      )}
    </div>
  );
}
