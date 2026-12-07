/**
 * HU-056 — buscador de clientes activos sobre `GET /api/clientes?q=` para la edición de la póliza
 * (tomador y asegurado). Mismo comportamiento que el del asistente de emisión (HU-014 RN-3).
 */

import { useEffect, useState } from 'react';
import { listarClientes } from '../../api/clientes';
import { useConsulta } from '../../api/useConsulta';
import { LIMITE_BUSQUEDA } from '../../data/limites';

type Props = {
  id: string;
  testId: string;
  valor: string;
  seleccionado: boolean;
  error: boolean;
  disabled?: boolean;
  onElegir: (id: number, nombre: string) => void;
  onEscribir: (texto: string) => void;
};

export default function BuscadorCliente({ id, testId, valor, seleccionado, error, disabled, onElegir, onEscribir }: Props) {
  const [abierto, setAbierto] = useState(false);
  const termino = valor.trim();
  const buscar = abierto && !seleccionado && termino.length >= 2;
  // Se busca 250 ms después de la última tecla.
  const [debounced, setDebounced] = useState(termino);
  useEffect(() => {
    const t = window.setTimeout(() => setDebounced(termino), 250);
    return () => window.clearTimeout(t);
  }, [termino]);
  const resultados = useConsulta((signal) => listarClientes({ q: debounced }, signal), [debounced], {
    activa: buscar && debounced.length >= 2,
  });
  const opciones = (resultados.datos?.resultados ?? []).filter((c) => c.estado !== 'Inactivo').slice(0, 8);

  return (
    <div style={{ position: 'relative' }}>
      <input
        id={id}
        className={`inp${error ? ' err' : ''}`}
        placeholder="Buscar cliente…"
        maxLength={LIMITE_BUSQUEDA}
        value={valor}
        autoComplete="off"
        disabled={disabled}
        onChange={(e) => {
          onEscribir(e.target.value);
          setAbierto(true);
        }}
        onFocus={() => setAbierto(true)}
        data-testid={testId}
        aria-autocomplete="list"
      />
      {buscar && opciones.length > 0 && (
        <div className="card" role="listbox" style={{ position: 'absolute', zIndex: 20, left: 0, right: 0, top: '100%', marginTop: 4, padding: 6, maxHeight: 280, overflowY: 'auto' }}>
          {opciones.map((c) => (
            <div
              key={c.id}
              className="ctype"
              role="option"
              aria-selected={false}
              onMouseDown={(e) => e.preventDefault()}
              onClick={() => {
                onElegir(c.id, c.nombre);
                setAbierto(false);
              }}
              data-testid={`${testId}-opcion`}
            >
              <div>
                <div className="ctype-t">{c.nombre}</div>
                <div className="ctype-d">{c.tipo_documento} {c.documento} · {c.estado}</div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
