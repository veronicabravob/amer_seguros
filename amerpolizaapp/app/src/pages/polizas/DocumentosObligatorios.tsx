/**
 * HU-032 — documentos obligatorios del paso 4 del asistente (emisión y renovación).
 *
 * Una fila por documento que exige la línea del ramo: se carga con la póliza, o ya está cumplido
 * por la cédula de la ficha del cliente o por el documento de la póliza anterior (renovación).
 * Los archivos se envían con la póliza al guardar (design D3); aquí sólo se eligen.
 *
 * HU-044 D1: debajo, los documentos adicionales (opcionales) que la línea no exige: el Contrato.
 *
 * HU-052: «Cargar otro documento» agrega tantos soportes como se necesiten (cámara de comercio,
 * pagaré, facturas…), cada uno con el nombre que lo identifica; se puede corregir o quitar antes
 * de guardar la póliza.
 */

import { useRef } from 'react';
import type { DocumentoExigible, DocumentoRequerido } from '../../api/documentos';
import { MAX_NOMBRE_DOCUMENTO, MAX_OTROS_DOCUMENTOS, type OtroDocumento } from '../../api/emision';
import { FORMATOS_ARCHIVO, tamanoLegible, TAMANO_MAXIMO_ARCHIVO } from '../../api/expediente';

export type ErroresDocumentos = Partial<Record<DocumentoExigible, string>>;

type Props = {
  requeridos: readonly DocumentoRequerido[];
  archivos: Partial<Record<DocumentoExigible, File | null>>;
  errores: ErroresDocumentos;
  /** El ramo principal del ramo elegido, para el texto de ayuda. */
  linea: string;
  cargando: boolean;
  error: string | null;
  onElegir: (tipo: DocumentoExigible, archivo: File | null) => void;
  onReintentar: () => void;
  /** HU-044: documentos opcionales que se pueden adjuntar con la póliza. */
  adicionales?: readonly DocumentoRequerido[];
  /** HU-044: en una renovación el contrato de la póliza anterior se copia si no se carga otro. */
  renovacion?: boolean;
  /** HU-052: otros documentos con nombre; sin `onAgregarOtro` no se ofrece cargarlos. */
  otros?: readonly OtroDocumento[];
  /** HU-052: error de cada otro documento, por su `clave`. */
  erroresOtros?: Readonly<Record<number, string>>;
  /** HU-052: error al elegir un archivo (formato o tamaño) antes de agregarlo. */
  errorOtro?: string | null;
  onAgregarOtro?: (archivo: File) => void;
  onNombreOtro?: (clave: number, nombre: string) => void;
  onQuitarOtro?: (clave: number) => void;
};

const CUMPLIDO: Record<Exclude<DocumentoRequerido['origen'], 'cargar'>, string> = {
  cliente: 'Ya está en la ficha del cliente',
  poliza_anterior: 'Se toma de la póliza anterior',
  // HU-057: la cédula ya se entregó con otra póliza del mismo cliente.
  otra_poliza: 'Ya está en otra póliza del cliente',
};

export default function DocumentosObligatorios({
  requeridos,
  archivos,
  errores,
  linea,
  cargando,
  error,
  onElegir,
  onReintentar,
  adicionales = [],
  renovacion = false,
  otros = [],
  erroresOtros = {},
  errorOtro = null,
  onAgregarOtro,
  onNombreOtro,
  onQuitarOtro,
}: Props) {
  const entradaOtro = useRef<HTMLInputElement>(null);
  if (error !== null) {
    return (
      <div className="hint err" role="alert" style={{ marginBottom: 18 }} data-testid="documentos-error">
        No se pudieron consultar los documentos obligatorios: {error}{' '}
        <button className="btn btn-sm" type="button" onClick={onReintentar}>
          Reintentar
        </button>
      </div>
    );
  }
  const conOtros = onAgregarOtro !== undefined;
  const opcionales =
    adicionales.length === 0 && !conOtros ? null : (
      <div style={{ marginBottom: 22 }} data-testid="documentos-adicionales">
        <div className="lbl">Documentos adicionales</div>
        <p className="hint" style={{ margin: '2px 0 4px' }}>
          Opcional: se guardan en los archivos de la póliza.
          {renovacion && ' Si no cargas uno nuevo, se copia el contrato de la póliza anterior (si lo tiene).'}{' '}
          {FORMATOS_ARCHIVO.texto}.
        </p>
        {adicionales.map((d) => (
          <FilaDocumento
            key={d.tipo}
            documento={d}
            archivo={archivos[d.tipo] ?? null}
            error={errores[d.tipo]}
            onElegir={(archivo) => onElegir(d.tipo, archivo)}
          />
        ))}
        {conOtros && (
          <>
            {otros.map((o, i) => (
              <FilaOtro
                key={o.clave}
                otro={o}
                indice={i}
                error={erroresOtros[o.clave]}
                onNombre={(nombre) => onNombreOtro?.(o.clave, nombre)}
                onQuitar={() => onQuitarOtro?.(o.clave)}
              />
            ))}
            <div className="trow" style={{ gap: 12 }}>
              <span className="trow-l hint" style={{ margin: 0 }}>
                ¿Más soportes? Cámara de comercio, pagarés, facturas…
              </span>
              <button
                className="btn btn-sm"
                type="button"
                onClick={() => entradaOtro.current?.click()}
                disabled={otros.length >= MAX_OTROS_DOCUMENTOS}
                title={otros.length >= MAX_OTROS_DOCUMENTOS ? `Hasta ${MAX_OTROS_DOCUMENTOS} documentos a la vez` : undefined}
                data-testid="btn-cargar-otro-documento"
              >
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M12 5v14M5 12h14" />
                </svg>
                Cargar otro documento
              </button>
              <input
                ref={entradaOtro}
                type="file"
                accept={FORMATOS_ARCHIVO.accept}
                style={{ display: 'none' }}
                aria-label="Archivo de otro documento"
                onChange={(ev) => {
                  const elegido = ev.target.files?.[0];
                  if (elegido) onAgregarOtro?.(elegido);
                  ev.target.value = '';
                }}
                data-testid="otro-documento-archivo"
              />
            </div>
            {errorOtro && (
              <span className="hint err" role="alert" data-testid="error-otro-documento">
                {errorOtro}
              </span>
            )}
          </>
        )}
      </div>
    );
  if (requeridos.length === 0) return opcionales;
  return (
    <>
    <div style={{ marginBottom: 22 }} data-testid="documentos-obligatorios" aria-busy={cargando || undefined}>
      <div className="lbl">
        Documentos obligatorios <span className="req">*</span>
      </div>
      <p className="hint" style={{ margin: '2px 0 4px' }} id="documentos-ayuda">
        El ramo {linea} exige estos documentos: la póliza no se guarda sin ellos. {FORMATOS_ARCHIVO.texto} ·
        máximo {tamanoLegible(TAMANO_MAXIMO_ARCHIVO)} por archivo.
      </p>
      {requeridos.map((d) => (
        <FilaDocumento
          key={d.tipo}
          documento={d}
          archivo={archivos[d.tipo] ?? null}
          error={errores[d.tipo]}
          onElegir={(archivo) => onElegir(d.tipo, archivo)}
        />
      ))}
    </div>
    {opcionales}
    </>
  );
}

function FilaDocumento({
  documento,
  archivo,
  error,
  onElegir,
}: {
  documento: DocumentoRequerido;
  archivo: File | null;
  error?: string;
  onElegir: (archivo: File | null) => void;
}) {
  const entrada = useRef<HTMLInputElement>(null);
  const id = `documento-${documento.tipo}`;
  const cumplido = documento.origen === 'cargar' ? null : CUMPLIDO[documento.origen];
  return (
    <div data-testid={id} data-origen={documento.origen}>
      <div className="trow" style={{ gap: 12 }}>
        <span className="trow-l">{documento.etiqueta}</span>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
          {cumplido !== null && archivo === null && (
            <span className="hint" style={{ color: 'var(--grn)', fontWeight: 600 }} data-testid={`${id}-cumplido`}>
              {cumplido}
            </span>
          )}
          {archivo !== null && (
            <span className="ftag" title={archivo.name} data-testid={`${id}-nombre`} style={{ maxWidth: 220, overflow: 'hidden', textOverflow: 'ellipsis' }}>
              {archivo.name}
            </span>
          )}
          {archivo !== null && (
            <button
              className="actbtn del"
              type="button"
              aria-label={`Quitar ${documento.etiqueta.toLowerCase()}`}
              onClick={() => onElegir(null)}
              data-testid={`${id}-quitar`}
            >
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M18 6L6 18M6 6l12 12" />
              </svg>
            </button>
          )}
          {(cumplido === null || archivo !== null) && (
            <button
              className={`btn btn-sm${archivo === null ? ' btn-pri' : ''}`}
              type="button"
              onClick={() => entrada.current?.click()}
              aria-describedby="documentos-ayuda"
              data-testid={`${id}-cargar`}
            >
              {archivo === null ? 'Cargar archivo' : 'Cambiar'}
            </button>
          )}
          <input
            ref={entrada}
            type="file"
            accept={FORMATOS_ARCHIVO.accept}
            style={{ display: 'none' }}
            aria-label={`Archivo de ${documento.etiqueta.toLowerCase()}`}
            onChange={(ev) => {
              const elegido = ev.target.files?.[0];
              if (elegido) onElegir(elegido);
              ev.target.value = '';
            }}
            data-testid={`${id}-archivo`}
          />
        </div>
      </div>
      {error && (
        <span className="hint err" role="alert" data-testid={`error-documento_${documento.tipo}`}>
          {error}
        </span>
      )}
    </div>
  );
}

/** HU-052: un documento adicional elegido, con el campo para su nombre (obligatorio). */
function FilaOtro({
  otro,
  indice,
  error,
  onNombre,
  onQuitar,
}: {
  otro: OtroDocumento;
  indice: number;
  error?: string;
  onNombre: (nombre: string) => void;
  onQuitar: () => void;
}) {
  const id = `otro-documento-nombre-${indice}`;
  return (
    <div data-testid="otro-documento">
      <div className="trow" style={{ gap: 12 }}>
        <div className="field" style={{ flex: 1, minWidth: 0, margin: 0 }}>
          <label className="lbl" htmlFor={id}>
            Nombre del documento <span className="req">*</span>
          </label>
          <input
            id={id}
            className={`inp${error ? ' err' : ''}`}
            maxLength={MAX_NOMBRE_DOCUMENTO}
            placeholder="Ej.: Cámara de comercio, Pagaré, Factura"
            value={otro.nombre}
            onChange={(ev) => onNombre(ev.target.value)}
            aria-invalid={error !== undefined || undefined}
            data-testid="otro-documento-nombre"
          />
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
          <span
            className="ftag"
            title={otro.archivo.name}
            data-testid="otro-documento-archivo-nombre"
            style={{ maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis' }}
          >
            {otro.archivo.name}
          </span>
          <button
            className="actbtn del"
            type="button"
            aria-label={`Quitar ${otro.nombre.trim() || otro.archivo.name}`}
            onClick={onQuitar}
            data-testid="otro-documento-quitar"
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M18 6L6 18M6 6l12 12" />
            </svg>
          </button>
        </div>
      </div>
      {error && (
        <span className="hint err" role="alert" data-testid="error-otro-documento-fila">
          {error}
        </span>
      )}
    </div>
  );
}
