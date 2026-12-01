import { useEffect, useId, useLayoutEffect, useMemo, useRef, useState, type CSSProperties, type KeyboardEvent } from 'react';
import {
  filtrarOpciones,
  normalizarSeleccion,
  resumen,
  todos,
  type Opcion,
  type Seleccion,
  type Textos,
} from './seleccion';
import { MOVIL, ubicarPanel } from './ubicarPanel';

/**
 * HU-047 — El único filtro de selección múltiple de la aplicación.
 *
 * Un botón con el resumen («Todos los ramos», «Autos», «3 ramos», «Todos menos 2») que abre un
 * panel con búsqueda (sin tildes ni mayúsculas), casillas, «Seleccionar todo» / «Ninguno» sobre
 * lo que muestra la búsqueda, modo Incluir / Excluir y «Limpiar». Lo marcado se aplica al
 * cerrar el panel («Aplicar», Esc o clic fuera): así marcar cinco opciones es una consulta y
 * no cinco.
 *
 * Teclado: en el botón, Enter / Espacio / flecha abajo abren; en la lista, flechas, Inicio y Fin
 * mueven, Espacio o Enter marcan; Esc cierra; Tab no sale del panel mientras está abierto.
 *
 * `data-testid`: el botón lleva `testId`; el panel `${testId}-panel`, la búsqueda
 * `${testId}-buscar`, cada opción `${testId}-opcion`, el modo `${testId}-incluir` /
 * `${testId}-excluir` y los botones `${testId}-todo`, `-ninguno`, `-limpiar` y `-aplicar`.
 */
export type FiltroMultipleProps<T extends string | number> = Textos & {
  /** Nombre del filtro para lectores de pantalla y el título del panel («Aseguradora»). */
  etiqueta: string;
  opciones: Opcion<T>[];
  valor: Seleccion<T>;
  onChange: (s: Seleccion<T>) => void;
  testId: string;
  /** Sin modo Excluir (p. ej. listas de dos opciones). */
  sinExcluir?: boolean;
  /** Mientras llegan las opciones. */
  cargando?: boolean;
};

const FOCO = 'input, button:not([disabled]), [tabindex="0"]';

export default function FiltroMultiple<T extends string | number>({
  etiqueta,
  opciones,
  valor,
  onChange,
  testId,
  todos: textoTodos,
  plural,
  sinExcluir = false,
  cargando = false,
}: FiltroMultipleProps<T>) {
  const base = useId();
  const [abierto, setAbierto] = useState(false);
  const [borrador, setBorrador] = useState<Seleccion<T>>(valor);
  const [buscado, setBuscado] = useState('');
  const [activa, setActiva] = useState(0);
  const contenedor = useRef<HTMLDivElement>(null);
  const boton = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const buscador = useRef<HTMLInputElement>(null);
  const lista = useRef<HTMLDivElement>(null);
  const [posicion, setPosicion] = useState<CSSProperties | undefined>(undefined);

  const visibles = useMemo(() => filtrarOpciones(opciones, buscado), [opciones, buscado]);
  const textos = { todos: textoTodos, plural };
  const activo = valor.valores.length > 0;

  function abrir() {
    setBorrador(valor);
    setBuscado('');
    setActiva(0);
    setAbierto(true);
  }

  /** Cierra aplicando lo marcado (si cambió) y devuelve el foco al botón. */
  function cerrar(aplicar: Seleccion<T> | null = borrador, enfocar = true) {
    setAbierto(false);
    if (aplicar !== null) {
      const final = normalizarSeleccion(aplicar, opciones);
      const igual =
        final.excluir === valor.excluir &&
        final.valores.length === valor.valores.length &&
        final.valores.every((v) => valor.valores.includes(v));
      if (!igual) onChange(final);
    }
    if (enfocar) boton.current?.focus();
  }

  // Ubica el panel al abrir y lo sigue al hacer scroll o cambiar el tamaño de la ventana.
  useLayoutEffect(() => {
    if (!abierto) return;
    function ubicar() {
      if (boton.current === null || panel.current === null) return;
      if (window.matchMedia?.(MOVIL).matches) {
        setPosicion(undefined);
        return;
      }
      const r = boton.current.getBoundingClientRect();
      const p = ubicarPanel(
        r,
        { ancho: panel.current.offsetWidth, alto: panel.current.scrollHeight },
        { ancho: window.innerWidth, alto: window.innerHeight },
      );
      setPosicion({ position: 'fixed', right: 'auto', left: p.left, top: p.top, maxHeight: p.maxHeight });
    }
    ubicar();
    window.addEventListener('resize', ubicar);
    window.addEventListener('scroll', ubicar, true);
    return () => {
      window.removeEventListener('resize', ubicar);
      window.removeEventListener('scroll', ubicar, true);
    };
  }, [abierto]);

  // Foco en la búsqueda al abrir.
  useEffect(() => {
    if (abierto) buscador.current?.focus();
  }, [abierto]);

  // Clic fuera: aplica y cierra (sin robar el foco a lo que se tocó).
  useEffect(() => {
    if (!abierto) return;
    function fuera(e: MouseEvent) {
      if (contenedor.current && !contenedor.current.contains(e.target as Node)) cerrar(borrador, false);
    }
    document.addEventListener('mousedown', fuera);
    return () => document.removeEventListener('mousedown', fuera);
  });

  function alternar(v: T) {
    setBorrador((b) => ({
      ...b,
      valores: b.valores.includes(v) ? b.valores.filter((x) => x !== v) : [...b.valores, v],
    }));
  }

  function marcarVisibles(marcar: boolean) {
    setBorrador((b) => {
      const ids = visibles.map((o) => o.valor);
      const resto = b.valores.filter((v) => !ids.includes(v));
      return { ...b, valores: marcar ? [...resto, ...ids] : resto };
    });
  }

  function teclaBoton(e: KeyboardEvent<HTMLButtonElement>) {
    if (e.key === 'ArrowDown' && !abierto) {
      e.preventDefault();
      abrir();
    }
  }

  function moverA(i: number) {
    const n = visibles.length;
    if (n === 0) return;
    const destino = (i + n) % n;
    setActiva(destino);
    lista.current?.querySelector(`[data-indice="${destino}"]`)?.scrollIntoView?.({ block: 'nearest' });
  }

  function teclaLista(e: KeyboardEvent<HTMLDivElement>) {
    if (e.key === 'ArrowDown') moverA(activa + 1);
    else if (e.key === 'ArrowUp') moverA(activa - 1);
    else if (e.key === 'Home') moverA(0);
    else if (e.key === 'End') moverA(visibles.length - 1);
    else if ((e.key === ' ' || e.key === 'Enter') && visibles[activa]) alternar(visibles[activa].valor);
    else return;
    e.preventDefault();
  }

  function teclaBuscador(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setActiva(0);
      lista.current?.focus();
    } else if (e.key === 'Enter' && visibles.length === 1) {
      e.preventDefault();
      alternar(visibles[0].valor);
    }
  }

  /** Esc cierra; Tab no se escapa del panel (foco atrapado). */
  function teclaPanel(e: KeyboardEvent<HTMLDivElement>) {
    if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      cerrar();
      return;
    }
    if (e.key !== 'Tab' || panel.current === null) return;
    const enfocables = Array.from(panel.current.querySelectorAll<HTMLElement>(FOCO));
    if (enfocables.length === 0) return;
    const primero = enfocables[0];
    const ultimo = enfocables[enfocables.length - 1];
    if (e.shiftKey && document.activeElement === primero) {
      e.preventDefault();
      ultimo.focus();
    } else if (!e.shiftKey && document.activeElement === ultimo) {
      e.preventDefault();
      primero.focus();
    }
  }

  const idLista = `${base}-lista`;
  const idOpcion = (i: number) => `${base}-op-${i}`;
  const marcadas = borrador.valores.length;

  return (
    <div className="fm" ref={contenedor}>
      <button
        ref={boton}
        type="button"
        className={`sel fm-btn${activo ? ' on' : ''}`}
        aria-haspopup="listbox"
        aria-expanded={abierto}
        aria-label={`${etiqueta}: ${resumen(valor, opciones, textos)}`}
        title={resumen(valor, opciones, textos)}
        data-testid={testId}
        onClick={() => (abierto ? cerrar() : abrir())}
        onKeyDown={teclaBoton}
      >
        {resumen(valor, opciones, textos)}
      </button>

      {abierto && (
        <>
          <div className="fm-ov" aria-hidden="true" onClick={() => cerrar(borrador, false)} />
          <div
            ref={panel}
            className="fm-panel"
            style={posicion}
            role="dialog"
            aria-modal="true"
            aria-label={`Filtrar por ${etiqueta.toLowerCase()}`}
            data-testid={`${testId}-panel`}
            onKeyDown={teclaPanel}
          >
            <div className="fm-hd">
              <span className="fm-t">{etiqueta}</span>
              {!sinExcluir && (
                <div className="seg fm-modo" role="group" aria-label="Modo del filtro">
                  <button
                    type="button"
                    className={borrador.excluir ? '' : 'on'}
                    aria-pressed={!borrador.excluir}
                    data-testid={`${testId}-incluir`}
                    onClick={() => setBorrador((b) => ({ ...b, excluir: false }))}
                  >
                    Incluir
                  </button>
                  <button
                    type="button"
                    className={borrador.excluir ? 'on' : ''}
                    aria-pressed={borrador.excluir}
                    data-testid={`${testId}-excluir`}
                    onClick={() => setBorrador((b) => ({ ...b, excluir: true }))}
                  >
                    Excluir
                  </button>
                </div>
              )}
            </div>
            <div className="fm-buscar">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <circle cx="11" cy="11" r="8" />
                <path d="M21 21l-4-4" />
              </svg>
              <input
                ref={buscador}
                type="search"
                placeholder={`Buscar ${plural}…`}
                aria-label={`Buscar ${plural}`}
                aria-controls={idLista}
                value={buscado}
                data-testid={`${testId}-buscar`}
                onChange={(e) => {
                  setBuscado(e.target.value);
                  setActiva(0);
                }}
                onKeyDown={teclaBuscador}
              />
            </div>
            <div className="fm-acc">
              <button type="button" className="btn btn-gh btn-sm" data-testid={`${testId}-todo`} onClick={() => marcarVisibles(true)} disabled={visibles.length === 0}>
                Seleccionar todo
              </button>
              <button type="button" className="btn btn-gh btn-sm" data-testid={`${testId}-ninguno`} onClick={() => marcarVisibles(false)} disabled={visibles.length === 0}>
                Ninguno
              </button>
            </div>
            {borrador.excluir && <p className="fm-ayuda">Marca lo que quieres dejar fuera.</p>}
            <div
              ref={lista}
              id={idLista}
              className="fm-lista"
              role="listbox"
              aria-multiselectable="true"
              aria-label={etiqueta}
              tabIndex={0}
              aria-activedescendant={visibles.length > 0 ? idOpcion(activa) : undefined}
              onKeyDown={teclaLista}
            >
              {cargando ? (
                <div className="fm-vacio">Cargando…</div>
              ) : visibles.length === 0 ? (
                <div className="fm-vacio">{opciones.length === 0 ? 'No hay opciones' : 'Sin coincidencias'}</div>
              ) : (
                visibles.map((o, i) => {
                  const marcada = borrador.valores.includes(o.valor);
                  return (
                    <div
                      key={String(o.valor)}
                      id={idOpcion(i)}
                      data-indice={i}
                      role="option"
                      aria-selected={marcada}
                      className={`fm-op${i === activa ? ' act' : ''}${marcada && borrador.excluir ? ' fuera' : ''}`}
                      data-testid={`${testId}-opcion`}
                      onMouseDown={(e) => e.preventDefault()}
                      onClick={() => {
                        setActiva(i);
                        alternar(o.valor);
                      }}
                    >
                      <input type="checkbox" className="ck" checked={marcada} readOnly tabIndex={-1} aria-hidden="true" />
                      <span className="fm-op-t">{o.etiqueta}</span>
                      {o.conteo !== undefined && <span className="chip-ct">{o.conteo}</span>}
                    </div>
                  );
                })
              )}
            </div>
            <div className="fm-pie">
              <span className="fm-cuenta" aria-live="polite">
                {marcadas === 0 ? textoTodos : `${marcadas} ${borrador.excluir ? 'por excluir' : 'marcadas'}`}
              </span>
              <button type="button" className="btn btn-sm" data-testid={`${testId}-limpiar`} onClick={() => cerrar(todos())}>
                Limpiar
              </button>
              <button type="button" className="btn btn-pri btn-sm" data-testid={`${testId}-aplicar`} onClick={() => cerrar()}>
                Aplicar
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
