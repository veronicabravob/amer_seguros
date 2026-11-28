/**
 * Diálogo de exportación (HU-025, design D8): cuántos registros se exportan, de dónde (filtro o
 * selección) y en qué formato. Con cero registros avisa y no ofrece descargar (CA-5).
 */

import { useState } from 'react';
import Modal from '../ui/Modal';
import { ApiError } from '../../api/client';
import {
  exportar,
  type FormatoExportacion,
  type ModuloExportable,
  type PedidoExportacion,
} from '../../api/exportar';
import { textoAlcance, type Sustantivo } from '../../data/seleccion';

export const MENSAJE_VACIA = 'No hay registros para exportar';

const FORMATOS: { valor: FormatoExportacion; etiqueta: string }[] = [
  { valor: 'xlsx', etiqueta: 'Excel (.xlsx)' },
  { valor: 'csv', etiqueta: 'CSV (.csv, UTF-8)' },
];

export default function DialogoExportar({
  modulo,
  sustantivo,
  cantidad,
  ids,
  filtros,
  onCerrar,
}: {
  modulo: ModuloExportable;
  sustantivo: Sustantivo;
  /** Registros que se exportarán (lo que dice el listado o la selección). */
  cantidad: number;
  /** CA-2: la selección; sin ella se exporta lo filtrado. */
  ids?: number[];
  filtros: PedidoExportacion['filtros'];
  onCerrar: () => void;
}) {
  const [formato, setFormato] = useState<FormatoExportacion>('xlsx');
  const [enviando, setEnviando] = useState(false);
  const [aviso, setAviso] = useState<string | null>(cantidad === 0 ? MENSAJE_VACIA : null);
  const seleccion = ids !== undefined && ids.length > 0;

  async function descargarArchivo() {
    setEnviando(true);
    setAviso(null);
    try {
      await exportar(modulo, { formato, ids: seleccion ? ids : undefined, filtros: seleccion ? {} : filtros });
      onCerrar();
    } catch (fallo) {
      setAviso(fallo instanceof ApiError ? fallo.message : 'No se pudo generar el archivo');
      setEnviando(false);
    }
  }

  return (
    <Modal title={`Exportar ${sustantivo.plural}`} onClose={onCerrar}>
      <div data-testid="exportar-dialogo">
        {aviso !== null && (
          <div className="login-err" role="alert" data-testid="exportar-aviso">
            {aviso}
          </div>
        )}
        {cantidad > 0 && (
          <>
            <p style={{ fontSize: 13.5, color: 'var(--ink2)' }} data-testid="exportar-alcance">
              {textoAlcance(cantidad, sustantivo, seleccion)}.
            </p>
            <div className="field" style={{ marginTop: 12 }}>
              <span className="lbl">Formato</span>
              <div className="seg" role="radiogroup" aria-label="Formato del archivo">
                {FORMATOS.map((f) => (
                  <button
                    key={f.valor}
                    type="button"
                    role="radio"
                    aria-checked={formato === f.valor}
                    className={formato === f.valor ? 'on' : ''}
                    onClick={() => setFormato(f.valor)}
                    data-testid={`exportar-formato-${f.valor}`}
                  >
                    {f.etiqueta}
                  </button>
                ))}
              </div>
            </div>
          </>
        )}
        <div style={{ display: 'flex', gap: 10, marginTop: 16 }}>
          <button className="btn" style={{ flex: 1 }} type="button" onClick={onCerrar} data-testid="btn-cancelar-exportar">
            {cantidad > 0 ? 'Cancelar' : 'Cerrar'}
          </button>
          {cantidad > 0 && (
            <button
              className="btn btn-pri"
              style={{ flex: 1, justifyContent: 'center' }}
              type="button"
              onClick={descargarArchivo}
              disabled={enviando}
              data-testid="btn-descargar"
            >
              {enviando ? 'Generando…' : 'Descargar'}
            </button>
          )}
        </div>
      </div>
    </Modal>
  );
}
