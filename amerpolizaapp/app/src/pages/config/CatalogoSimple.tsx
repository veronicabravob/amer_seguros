/**
 * Pantalla común de los catálogos simples (HU-006): coberturas, motivos de estado de póliza,
 * estados de siniestro y tipos de afiliación.
 *
 * Las cuatro pantallas tienen la misma estructura (encabezado, buscador, tabla, modal de alta y
 * edición, borrado con confirmación); cada una sólo aporta sus textos, sus columnas extra y sus
 * campos extra del modal. Todo con las clases que ya usaba el prototipo.
 */

import { useState, type ReactNode } from 'react';
import { useNavigate } from 'react-router-dom';
import { ApiError } from '../../api/client';
import {
  cambiarEstadoEnCatalogo,
  crearEnCatalogo,
  editarEnCatalogo,
  eliminarDeCatalogo,
  listarCatalogo,
  type ElementoCatalogo,
  type EntradaCatalogo,
  type RecursoCatalogo,
} from '../../api/parametros';
import { useConsulta } from '../../api/useConsulta';
import Modal from '../../components/ui/Modal';
import Switch from '../../components/ui/Switch';
import { fechaCorta } from '../../data/fechas';
import { LIMITE_BUSQUEDA, LIMITES } from '../../data/limites';

export type ColumnaExtra<T> = {
  encabezado: string;
  /** Centra encabezado y celda (`.tc`), como las marcas de los motivos. */
  centrada?: boolean;
  celda: (elemento: T) => ReactNode;
};

export type CamposExtraProps<E> = {
  entrada: E;
  cambiar: (parcial: Partial<E>) => void;
  errores: Partial<Record<string, string>>;
};

export type CatalogoSimpleProps<T extends ElementoCatalogo, E extends EntradaCatalogo> = {
  recurso: RecursoCatalogo;
  /** Prefijo de los `data-testid` (`cobertura` → `cobertura-fila`, `btn-crear-cobertura`…). */
  prefijo: string;
  titulo: string;
  subtitulo: string;
  textoCrear: string;
  tituloCrear: string;
  tituloEditar: string;
  buscarPlaceholder: string;
  nombrePlaceholder: string;
  /** Para el pie: "Mostrando 4 coberturas". */
  plural: string;
  entradaVacia: E;
  aEntrada: (elemento: T) => E;
  /** Cómo se pinta el nombre (p. ej. la etiqueta de color de los estados de siniestro). */
  celdaNombre?: (elemento: T) => ReactNode;
  columnasExtra?: ColumnaExtra<T>[];
  CamposExtra?: (props: CamposExtraProps<E>) => ReactNode;
  /**
   * Advertencia al apagar "Activo" en la edición (p. ej. un ramo principal que usan ramos,
   * HU-005 D13). `null` si no hay nada que advertir: inactivar siempre está permitido.
   */
  avisoInactivar?: (elemento: T) => string | null;
};

type Errores = { campos: Partial<Record<string, string>>; general: string | null };
const SIN_ERRORES: Errores = { campos: {}, general: null };

function erroresDe(fallo: unknown): Errores {
  if (fallo instanceof ApiError && fallo.campo) {
    return { campos: { [fallo.campo]: fallo.message }, general: null };
  }
  const mensaje = fallo instanceof Error ? fallo.message : 'No se pudo completar la operación';
  return { campos: {}, general: mensaje };
}

export function AvisoError({ mensaje, testid }: { mensaje: string; testid: string }) {
  return (
    <div className="login-err" role="alert" data-testid={testid}>
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
        <circle cx="12" cy="12" r="9" />
        <path d="M12 7v6" />
        <path d="M12 16.5v.5" />
      </svg>
      {mensaje}
    </div>
  );
}

export default function CatalogoSimple<T extends ElementoCatalogo, E extends EntradaCatalogo>(
  props: CatalogoSimpleProps<T, E>,
) {
  const {
    recurso,
    prefijo: p,
    titulo,
    subtitulo,
    textoCrear,
    tituloCrear,
    tituloEditar,
    buscarPlaceholder,
    nombrePlaceholder,
    plural,
    entradaVacia,
    aEntrada,
    celdaNombre,
    columnasExtra = [],
    CamposExtra,
    avisoInactivar,
  } = props;
  const navigate = useNavigate();

  const [search, setSearch] = useState('');
  const { datos, error, cargando, recargar } = useConsulta(
    (signal) => listarCatalogo<T>(recurso, search, signal),
    [recurso, search],
  );
  const elementos = datos ?? [];

  // Modal de alta/edición: `null` cerrado, `'nuevo'` alta, o el elemento que se edita.
  const [editando, setEditando] = useState<T | 'nuevo' | null>(null);
  const [entrada, setEntrada] = useState<E>(entradaVacia);
  const [activo, setActivo] = useState(true);
  const [errores, setErrores] = useState<Errores>(SIN_ERRORES);
  const [guardando, setGuardando] = useState(false);

  const [porEliminar, setPorEliminar] = useState<T | null>(null);
  const [errorEliminar, setErrorEliminar] = useState<string | null>(null);

  const esAlta = editando === 'nuevo';

  function abrirAlta() {
    setEntrada(entradaVacia);
    setActivo(true);
    setErrores(SIN_ERRORES);
    setEditando('nuevo');
  }

  function abrirEdicion(elemento: T) {
    setEntrada(aEntrada(elemento));
    setActivo(elemento.activo);
    setErrores(SIN_ERRORES);
    setEditando(elemento);
  }

  function cerrarModal() {
    setEditando(null);
  }

  const cambiar = (parcial: Partial<E>) => setEntrada((actual) => ({ ...actual, ...parcial }));

  async function guardar() {
    setGuardando(true);
    setErrores(SIN_ERRORES);
    try {
      if (editando === 'nuevo') {
        await crearEnCatalogo<T>(recurso, entrada);
      } else if (editando !== null) {
        await editarEnCatalogo<T>(recurso, editando.id, entrada);
        if (activo !== editando.activo) await cambiarEstadoEnCatalogo<T>(recurso, editando.id, activo);
      }
      setEditando(null);
      recargar();
    } catch (fallo) {
      setErrores(erroresDe(fallo));
    } finally {
      setGuardando(false);
    }
  }

  function abrirEliminar(elemento: T) {
    setErrorEliminar(null);
    setPorEliminar(elemento);
  }

  async function confirmarEliminar() {
    if (porEliminar === null) return;
    try {
      await eliminarDeCatalogo(recurso, porEliminar.id);
      setPorEliminar(null);
      recargar();
    } catch (fallo) {
      setErrorEliminar(fallo instanceof Error ? fallo.message : 'No se pudo eliminar');
    }
  }

  const errorNombre = errores.campos.nombre;
  const aviso =
    editando !== null && editando !== 'nuevo' && editando.activo && !activo && avisoInactivar
      ? avisoInactivar(editando)
      : null;
  const columnas = 3 + columnasExtra.length;

  return (
    <>
      <div className="det-back" onClick={() => navigate('/configuracion')}>
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        Volver a configuración
      </div>

      <div className="pagehd">
        <div>
          <h1 className="h1">{titulo}</h1>
          <p className="psub">{subtitulo}</p>
        </div>
        <button className="btn btn-pri" onClick={abrirAlta} type="button" data-testid={`btn-crear-${p}`}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
            <path d="M12 5v14M5 12h14" />
          </svg>
          {textoCrear}
        </button>
      </div>

      <div className="toolbar">
        <div className="tb-search" style={{ maxWidth: 320 }}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="11" cy="11" r="8" />
            <path d="M21 21l-4-4" />
          </svg>
          <input
            placeholder={buscarPlaceholder}
            aria-label={buscarPlaceholder.replace('…', '')}
            maxLength={LIMITE_BUSQUEDA}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            data-testid={`${p}-buscador`}
          />
        </div>
      </div>

      <div className="card tblwrap">
        {error !== null ? (
          <div className="empty" role="alert">
            {error.message}{' '}
            <button className="btn" type="button" onClick={recargar}>Reintentar</button>
          </div>
        ) : cargando && datos === null ? (
          <div className="empty" role="status">Cargando…</div>
        ) : (
          <table className="tbl">
            <thead>
              <tr>
                <th>Nombre</th>
                {columnasExtra.map((c) => (
                  <th key={c.encabezado} className={c.centrada ? 'tc' : undefined}>{c.encabezado}</th>
                ))}
                <th>Fecha de creación</th>
                <th style={{ width: 70 }}>Acción</th>
              </tr>
            </thead>
            <tbody>
              {elementos.map((e) => (
                <tr className="prow" key={e.id} data-testid={`${p}-fila`}>
                  <td>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <span data-testid={`${p}-fila-nombre`}>
                        {celdaNombre ? celdaNombre(e) : <span className="cli-nm">{e.nombre}</span>}
                      </span>
                      {!e.activo && (
                        <span className="badge st-off" data-testid={`${p}-inactivo`}>
                          <span className="b-dot" />
                          Inactivo
                        </span>
                      )}
                    </div>
                  </td>
                  {columnasExtra.map((c) => (
                    <td key={c.encabezado} className={c.centrada ? 'tc' : undefined}>{c.celda(e)}</td>
                  ))}
                  <td data-testid={`${p}-fecha`}>{fechaCorta(e.creado_en)}</td>
                  <td onClick={(ev) => ev.stopPropagation()}>
                    <div className="rowact">
                      <button
                        className="actbtn"
                        type="button"
                        aria-label={`Editar ${e.nombre}`}
                        onClick={() => abrirEdicion(e)}
                        data-testid={`${p}-editar`}
                      >
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                          <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
                          <path d="M18.5 2.5a2.12 2.12 0 0 1 3 3L12 15l-4 1 1-4z" />
                        </svg>
                      </button>
                      <button
                        className="actbtn"
                        type="button"
                        aria-label={`Eliminar ${e.nombre}`}
                        onClick={() => abrirEliminar(e)}
                        data-testid={`${p}-eliminar`}
                      >
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                          <path d="M3 6h18M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
                        </svg>
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {elementos.length === 0 && (
                <tr>
                  <td colSpan={columnas + 1} className="empty">No hay {plural} que coincidan con la búsqueda</td>
                </tr>
              )}
            </tbody>
          </table>
        )}
      </div>

      <div className="pager">
        <span data-testid={`${p}-total`}>Mostrando {elementos.length} {plural}</span>
      </div>

      {editando !== null && (
        <Modal title={esAlta ? tituloCrear : tituloEditar} onClose={cerrarModal}>
          {errores.general !== null && <AvisoError mensaje={errores.general} testid={`${p}-error`} />}
          <div className="field">
            <label className="lbl" htmlFor={`${p}-nombre`}>
              Nombre <span className="req">*</span>
            </label>
            <input
              id={`${p}-nombre`}
              className="inp"
              placeholder={nombrePlaceholder}
              value={entrada.nombre}
              onChange={(ev) => cambiar({ nombre: ev.target.value } as Partial<E>)}
              maxLength={LIMITES.catalogo.nombre}
              aria-invalid={errorNombre !== undefined}
              aria-describedby={errorNombre !== undefined ? `${p}-nombre-error` : undefined}
              autoFocus
              data-testid={`${p}-nombre`}
            />
            {errorNombre !== undefined && (
              <span id={`${p}-nombre-error`} className="hint req" data-testid={`${p}-nombre-error`}>
                {errorNombre}
              </span>
            )}
          </div>
          {CamposExtra && <CamposExtra entrada={entrada} cambiar={cambiar} errores={errores.campos} />}
          {!esAlta && (
            <div className="trow" style={{ borderBottom: 'none' }}>
              <span className="trow-l">Activo</span>
              <Switch on={activo} onToggle={() => setActivo((v) => !v)} />
            </div>
          )}
          {aviso !== null && (
            <span className="hint wn" role="status" data-testid={`${p}-aviso-inactivar`}>
              {aviso}
            </span>
          )}
          <div style={{ display: 'flex', gap: 10, marginTop: 12 }}>
            <button className="btn" style={{ flex: 1 }} onClick={cerrarModal} type="button">Cancelar</button>
            <button
              className="btn btn-pri"
              style={{ flex: 2, justifyContent: 'center' }}
              onClick={guardar}
              type="button"
              disabled={guardando}
              data-testid={`btn-guardar-${p}`}
            >
              {esAlta ? 'Crear' : 'Guardar cambios'}
            </button>
          </div>
        </Modal>
      )}

      {porEliminar !== null && (
        <Modal title={`Eliminar ${porEliminar.nombre}`} onClose={() => setPorEliminar(null)}>
          {errorEliminar !== null && <AvisoError mensaje={errorEliminar} testid={`${p}-eliminar-error`} />}
          <p style={{ fontSize: 13.5, color: 'var(--ink2)' }}>
            ¿Eliminar <b>{porEliminar.nombre}</b>? Si ya se usa en algún registro, inactívalo en su lugar.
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
              data-testid={`btn-confirmar-eliminar-${p}`}
            >
              Eliminar
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}
