/**
 * Tabla de archivos adjuntos con carga, descarga y eliminación lógica (HU-028, HU-031).
 *
 * La usan la pestaña "Archivos" de la póliza y la sección "Archivos del cliente" de su ficha; de
 * dónde salen los datos lo decide `fuente`.
 */

import { useRef, useState, type DragEvent, type ReactNode } from 'react';
import { haceCuanto } from '../../api/clientes';
import { FORMATOS_ARCHIVO, tamanoLegible, TAMANO_MAXIMO_ARCHIVO, validarArchivo } from '../../api/expediente';
import { useConsulta } from '../../api/useConsulta';
import { AvisoError, EncabezadoPestana } from '../../pages/polizas/expediente/comun';
import Modal from '../ui/Modal';

export type Adjunto = {
  id: number;
  nombre: string;
  tamano: number;
  tipo_contenido: string;
  subido_por: string | null;
  subido_en: string;
  /** HU-031 / HU-032: tipo de documento del archivo (cliente o póliza). */
  tipo_documento_texto?: string | null;
};

export type FuenteAdjuntos<A extends Adjunto> = {
  /** Cambia cuando cambia el dueño (póliza o cliente): vuelve a consultar. */
  clave: string;
  listar: (signal: AbortSignal) => Promise<A[]>;
  subir: (archivo: File, tipoDocumento: string) => Promise<A>;
  eliminar: (archivo: A) => Promise<void>;
  urlDescarga: (archivo: A) => string;
};

/** Etiqueta y color del icono según el formato del archivo. */
function formatoDe(a: Adjunto): { etiqueta: string; clase: string } {
  const ext = a.nombre.split('.').pop()?.toUpperCase() ?? '';
  if (a.tipo_contenido === 'application/pdf' || ext === 'PDF') return { etiqueta: 'PDF', clase: 'pdf' };
  if (a.tipo_contenido.startsWith('image/')) return { etiqueta: ext === 'JPEG' ? 'JPG' : ext || 'IMG', clase: 'img' };
  return { etiqueta: ext.slice(0, 4) || 'DOC', clase: '' };
}

export type OpcionTipo = { valor: string; etiqueta: string };

type Props<A extends Adjunto> = {
  fuente: FuenteAdjuntos<A>;
  titulo: string;
  /** Texto del listado vacío. */
  vacio: string;
  /** "la póliza" / "la ficha del cliente": dónde deja de verse un archivo eliminado. */
  donde: string;
  /** Cargar y eliminar exigen poder editar al dueño. */
  puedeEditar: boolean;
  /** Tras cargar o eliminar (p. ej. recargar contadores o la actividad). */
  alCambiar?: () => void;
  /** HU-031 / HU-032: lista fija de tipos de documento; sin ella no hay selector ni columna "Tipo". */
  tipos?: readonly OpcionTipo[];
  /** Muestra el contador de archivos junto al título. */
  contador?: boolean;
  testId?: string;
};

export default function ArchivosAdjuntos<A extends Adjunto>({
  fuente,
  titulo,
  vacio,
  donde,
  puedeEditar,
  alCambiar,
  tipos,
  contador = false,
  testId = 'archivos',
}: Props<A>) {
  // `fuente.clave` identifica al dueño: las funciones de `fuente` dependen sólo de él.
  const archivos = useConsulta((signal) => fuente.listar(signal), [fuente.clave]);
  const entrada = useRef<HTMLInputElement>(null);
  const [tipo, setTipo] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [subiendo, setSubiendo] = useState(false);
  const [arrastrando, setArrastrando] = useState(false);
  const [porEliminar, setPorEliminar] = useState<A | null>(null);
  const [errorEliminar, setErrorEliminar] = useState<string | null>(null);

  async function cargar(archivo: File | undefined) {
    if (archivo === undefined) return;
    setError(null);
    // La validación de la pantalla es una ayuda: la que cuenta es la del backend.
    const aviso = validarArchivo(archivo);
    if (aviso !== null) {
      setError(aviso);
      if (entrada.current) entrada.current.value = '';
      return;
    }
    setSubiendo(true);
    try {
      await fuente.subir(archivo, tipo);
      setTipo('');
      archivos.recargar();
      alCambiar?.();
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
      await fuente.eliminar(porEliminar);
      setPorEliminar(null);
      archivos.recargar();
      alCambiar?.();
    } catch (fallo) {
      setErrorEliminar(fallo instanceof Error ? fallo.message : 'No se pudo eliminar el archivo');
    }
  }

  const conTipo = tipos !== undefined;
  let encabezado: ReactNode = titulo;
  if (contador) {
    encabezado = (
      <>
        {titulo}{' '}
        <span className="pz-count" style={{ marginLeft: 6 }} data-testid="archivos-contador">
          {archivos.datos?.length ?? 0}
        </span>
      </>
    );
  }

  function soltar(ev: DragEvent<HTMLDivElement>) {
    ev.preventDefault();
    setArrastrando(false);
    if (!subiendo) cargar(ev.dataTransfer.files?.[0]);
  }

  return (
    <div className="card" data-testid={testId}>
      <EncabezadoPestana titulo={encabezado} />
      {puedeEditar && (
        <div
          className={`upz${arrastrando ? ' on' : ''}${subiendo ? ' busy' : ''}`}
          onDragOver={(ev) => {
            ev.preventDefault();
            if (!arrastrando) setArrastrando(true);
          }}
          onDragLeave={() => setArrastrando(false)}
          onDrop={soltar}
          data-testid="archivo-zona"
        >
          <div className="upz-ic">
            <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M12 16V4M7 9l5-5 5 5M5 20h14" />
            </svg>
          </div>
          <div className="upz-txt">
            <div className="upz-tt">
              {subiendo ? (
                'Cargando archivo…'
              ) : (
                <>
                  Arrastra un archivo aquí o{' '}
                  <button className="upz-link" type="button" onClick={() => entrada.current?.click()}>
                    selecciónalo
                  </button>
                </>
              )}
            </div>
            <p className="hint" id={`${testId}-formatos`} style={{ marginTop: 3 }}>
              {FORMATOS_ARCHIVO.texto} · máximo {tamanoLegible(TAMANO_MAXIMO_ARCHIVO)} por archivo
            </p>
          </div>
          <input
            ref={entrada}
            type="file"
            accept={FORMATOS_ARCHIVO.accept}
            onChange={(ev) => cargar(ev.target.files?.[0])}
            style={{ display: 'none' }}
            aria-label="Archivo a cargar"
            data-testid="archivo-carga"
          />
          <div className="upz-acc">
            {conTipo && (
              <select
                className="sel"
                aria-label="Tipo de documento"
                value={tipo}
                onChange={(ev) => setTipo(ev.target.value)}
                disabled={subiendo}
                data-testid="archivo-tipo"
              >
                <option value="">Tipo de documento (opcional)</option>
                {tipos.map((t) => (
                  <option key={t.valor} value={t.valor}>
                    {t.etiqueta}
                  </option>
                ))}
              </select>
            )}
            <button
              className="btn btn-pri btn-sm"
              type="button"
              disabled={subiendo}
              onClick={() => entrada.current?.click()}
              aria-describedby={`${testId}-formatos`}
              data-testid="btn-cargar-archivo"
            >
              {subiendo ? 'Cargando…' : 'Cargar archivo'}
            </button>
          </div>
        </div>
      )}
      {error !== null && (
        <div className="upz-err">
          <AvisoError mensaje={error} testid="archivo-error" />
        </div>
      )}
      {archivos.error !== null ? (
        <div className="empty">{archivos.error.message}</div>
      ) : archivos.datos === null ? (
        <div className="empty">Cargando archivos…</div>
      ) : archivos.datos.length === 0 ? (
        <div className="fempty" data-testid="archivos-vacio">
          <div className="upz-ic">
            <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z" />
              <path d="M14 3v6h6" />
            </svg>
          </div>
          {vacio}
        </div>
      ) : (
        <div className="tblwrap" style={{ marginTop: puedeEditar ? 12 : 0 }}>
          <table className="tbl">
            <thead>
              <tr>
                <th>Archivo</th>
                {conTipo && <th>Tipo</th>}
                <th>Subido por</th>
                <th>Fecha</th>
                <th aria-label="Acciones" />
              </tr>
            </thead>
            <tbody>
              {archivos.datos.map((a) => {
                const formato = formatoDe(a);
                return (
                  <tr key={a.id} data-testid="archivo-fila">
                    <td>
                      <div className="fnm">
                        <span className={`fic ${formato.clase}`} aria-hidden="true">
                          {formato.etiqueta}
                        </span>
                        <div style={{ minWidth: 0 }}>
                          <div className="fnm-t" title={a.nombre} data-testid="archivo-nombre">
                            {a.nombre}
                          </div>
                          <div className="fnm-s" data-testid="archivo-tamano">
                            {tamanoLegible(a.tamano)}
                          </div>
                        </div>
                      </div>
                    </td>
                    {conTipo && (
                      <td data-testid="archivo-tipo-documento">
                        {a.tipo_documento_texto ? <span className="ftag">{a.tipo_documento_texto}</span> : '—'}
                      </td>
                    )}
                    <td data-testid="archivo-autor">{a.subido_por ?? '—'}</td>
                    <td data-testid="archivo-fecha" style={{ color: 'var(--ink2)' }}>
                      {haceCuanto(a.subido_en)}
                    </td>
                    <td>
                      <div className="rowact" style={{ opacity: 1 }}>
                        <a
                          className="actbtn"
                          href={fuente.urlDescarga(a)}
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
                            className="actbtn del"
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
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {porEliminar !== null && (
        <Modal title={`Eliminar ${porEliminar.nombre}`} onClose={() => setPorEliminar(null)}>
          {errorEliminar !== null && <AvisoError mensaje={errorEliminar} testid="archivo-eliminar-error" />}
          <p style={{ fontSize: 13.5, color: 'var(--ink2)' }}>
            ¿Eliminar <b>{porEliminar.nombre}</b>? Deja de verse en {donde}, pero se conserva para auditoría.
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
