/**
 * Diálogo de exportación (HU-025, design D8): cuántos registros se exportan, de dónde (filtro o
 * selección) y en qué formato. Con cero registros avisa y no ofrece descargar (CA-5).
 *
 * HU-042 (design D7, D8, D9): con `conRango`, al exportar lo filtrado ofrece un rango de fechas
 * Desde / Hasta y a qué fecha aplica: en pólizas expedición (por omisión) o inicio de vigencia; en
 * clientes la fecha de alta, única opción (el selector queda deshabilitado). El listado no
 * sabe cuántos registros caen en el rango: con rango el alcance no da el número.
 */

import { useState } from 'react';
import Modal from '../ui/Modal';
import { ApiError } from '../../api/client';
import {
  errorRango,
  exportar,
  FECHAS_RANGO,
  filtrosConRango,
  rangoActivo,
  rangoInicial,
  SIN_RANGO,
  textoRango,
  type FechaRango,
  type FormatoExportacion,
  type ModuloExportable,
  type PedidoExportacion,
  type RangoFechas,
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
  conRango = false,
  onCerrar,
}: {
  modulo: ModuloExportable;
  sustantivo: Sustantivo;
  /** Registros que se exportarán (lo que dice el listado o la selección). */
  cantidad: number;
  /** CA-2: la selección; sin ella se exporta lo filtrado. */
  ids?: number[];
  filtros: PedidoExportacion['filtros'];
  /** HU-042: ofrece el rango de fechas al exportar lo filtrado (pólizas y clientes). */
  conRango?: boolean;
  onCerrar: () => void;
}) {
  const [formato, setFormato] = useState<FormatoExportacion>('xlsx');
  const [enviando, setEnviando] = useState(false);
  const [aviso, setAviso] = useState<string | null>(cantidad === 0 ? MENSAJE_VACIA : null);
  const seleccion = ids !== undefined && ids.length > 0;
  const [rango, setRango] = useState<RangoFechas>(() => rangoInicial(modulo));
  const fechas = FECHAS_RANGO[modulo];
  const ofreceRango = conRango && !seleccion;
  const errorDelRango = ofreceRango ? errorRango(rango) : null;
  const conFechas = ofreceRango && rangoActivo(rango);

  function cambiarRango(cambio: Partial<RangoFechas>) {
    setRango((actual) => ({ ...actual, ...cambio }));
    setAviso(null);
  }

  async function descargarArchivo() {
    setEnviando(true);
    setAviso(null);
    try {
      await exportar(modulo, {
        formato,
        ids: seleccion ? ids : undefined,
        filtros: seleccion ? {} : filtrosConRango(filtros, ofreceRango ? rango : SIN_RANGO),
      });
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
              {conFechas
                ? `Se exportarán ${sustantivo.femenino ? 'las' : 'los'} ${sustantivo.plural} del filtro actual ${textoRango(rango)}`
                : textoAlcance(cantidad, sustantivo, seleccion)}
              .
            </p>
            {ofreceRango && (
              <div className="fgrid" style={{ marginTop: 12 }} data-testid="exportar-rango">
                <div className="field full">
                  <label className="lbl" htmlFor="exportar-fecha">
                    Exportar por
                  </label>
                  <select
                    id="exportar-fecha"
                    className="sel"
                    value={rango.fecha}
                    onChange={(ev) => cambiarRango({ fecha: ev.target.value as FechaRango })}
                    disabled={fechas.length === 1}
                    data-testid="exportar-fecha"
                  >
                    {fechas.map((f) => (
                      <option key={f.valor} value={f.valor}>
                        {f.etiqueta}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="field">
                  <label className="lbl" htmlFor="exportar-desde">
                    Desde
                  </label>
                  <input
                    id="exportar-desde"
                    className={errorDelRango !== null ? 'inp err' : 'inp'}
                    type="date"
                    value={rango.desde}
                    onChange={(ev) => cambiarRango({ desde: ev.target.value })}
                    aria-invalid={errorDelRango !== null}
                    aria-describedby={errorDelRango !== null ? 'exportar-desde-error' : undefined}
                    data-testid="exportar-desde"
                  />
                  {errorDelRango !== null && (
                    <span id="exportar-desde-error" className="hint err" data-testid="exportar-desde-error">
                      {errorDelRango}
                    </span>
                  )}
                </div>
                <div className="field">
                  <label className="lbl" htmlFor="exportar-hasta">
                    Hasta
                  </label>
                  <input
                    id="exportar-hasta"
                    className="inp"
                    type="date"
                    value={rango.hasta}
                    onChange={(ev) => cambiarRango({ hasta: ev.target.value })}
                    data-testid="exportar-hasta"
                  />
                </div>
                <span className="hint" style={{ gridColumn: '1 / -1' }}>
                  Opcional: deja las fechas vacías para exportar todo el filtro.
                </span>
              </div>
            )}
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
              disabled={enviando || errorDelRango !== null}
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
