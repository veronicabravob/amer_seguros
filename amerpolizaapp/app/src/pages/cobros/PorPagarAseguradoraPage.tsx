/**
 * HU-035 — detalle de lo que AMER debe girar a una aseguradora (`/cobros/por-pagar/:aseguradoraId`).
 *
 * Cuotas con saldo por girar (recibido por AMER, girado, pendiente) con casilla y valor a girar
 * editable (giro parcial, CA-3); las de saldo a favor (recibo anulado después de girar, D5) se
 * descuentan siempre y no se eligen. «Registrar giro» (lo seleccionado) o «Girar todo lo
 * pendiente» abren el modal con fecha, medio, referencia y la vista previa del valor (neto de
 * comisión si la aseguradora gira neto, CA-4). Al registrar se abre el comprobante.
 */

import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { erroresDe, hoyIso, montoDeEntrada, SIN_ERRORES, type ErroresFormulario } from '../../api/expediente';
import {
  MEDIOS_GIRO,
  obtenerDetallePorPagar,
  previsualizarGiro,
  registrarGiro,
  type CuotaPorGirar,
  type DetallePorPagar,
  type MedioGiro,
  valorValido,
} from '../../api/giros';
import { fechaDeDia } from '../../api/polizas';
import { pesosConSigno } from '../../api/recibos';
import { useConsulta } from '../../api/useConsulta';
import Modal from '../../components/ui/Modal';
import { pesos } from '../../data/helpers';
import { AvisoError, ErrorCampo, PieModal } from '../polizas/expediente/comun';

const FORMATO = new Intl.NumberFormat('es-CO', { maximumFractionDigits: 2 });

/** Texto del valor a girar de una cuota: "100.000" (o "100.000,5"). */
const textoDe = (valor: string | number) => FORMATO.format(Number(valor));

export default function PorPagarAseguradoraPage() {
  const { aseguradoraId } = useParams<{ aseguradoraId: string }>();
  const navigate = useNavigate();
  const id = Number(aseguradoraId);
  const valido = Number.isInteger(id) && id > 0;
  const { datos: d, error } = useConsulta((signal) => obtenerDetallePorPagar(id, signal), [id], { activa: valido });
  const [seleccion, setSeleccion] = useState<Record<number, string>>({});
  const [modal, setModal] = useState<'seleccion' | 'todo' | null>(null);

  if (!valido || error?.estado === 404) {
    return (
      <div className="card empty" data-testid="por-pagar-no-encontrada">
        Aseguradora no encontrada
        <div style={{ marginTop: 12 }}>
          <Link to="/cobros/por-pagar" className="btn btn-sm">Volver a Por pagar a aseguradoras</Link>
        </div>
      </div>
    );
  }
  if (error !== null) return <div className="card empty">{error.message}</div>;
  if (d === null) return <div className="card empty">Cargando…</div>;

  const elegibles = d.cuotas.filter((c) => Number(c.pendiente) > 0);
  const marcadas = elegibles.filter((c) => c.cuota_id in seleccion);
  const todas = elegibles.length > 0 && marcadas.length === elegibles.length;
  const invalidas = marcadas.filter((c) => !valorValido(seleccion[c.cuota_id], c.pendiente));
  const vista = previsualizarGiro(d.cuotas, montos(seleccion), d.aseguradora.gira_neto);

  function alternar(c: CuotaPorGirar) {
    setSeleccion((s) => {
      const siguiente = { ...s };
      if (c.cuota_id in siguiente) delete siguiente[c.cuota_id];
      else siguiente[c.cuota_id] = textoDe(c.pendiente);
      return siguiente;
    });
  }

  function alternarTodas(marcar: boolean) {
    setSeleccion(marcar ? Object.fromEntries(elegibles.map((c) => [c.cuota_id, textoDe(c.pendiente)])) : {});
  }

  return (
    <>
      <div className="det-back" onClick={() => navigate('/cobros/por-pagar')} role="link" data-testid="btn-volver-por-pagar">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        Volver a Por pagar a aseguradoras
      </div>
      <div className="pagehd">
        <div>
          <h1 className="h1" data-testid="por-pagar-nombre">{d.aseguradora.nombre}</h1>
          <p className="psub">
            NIT {d.aseguradora.nit}
            {d.aseguradora.cuenta_bancaria && <> · Cuenta {d.aseguradora.cuenta_bancaria}</>}
            {d.aseguradora.gira_neto && <> · <b data-testid="detalle-gira-neto">Gira neto de comisión</b></>}
          </p>
        </div>
        <button
          className="btn btn-pri"
          type="button"
          disabled={!d.puede_girar}
          onClick={() => setModal('todo')}
          data-testid="btn-girar-todo"
        >
          Girar todo lo pendiente
        </button>
      </div>

      <Resumen detalle={d} />

      {marcadas.length > 0 && (
        <div className="bulkbar" data-testid="giro-seleccion">
          <span className="bulk-n">
            {marcadas.length} cuota{marcadas.length === 1 ? '' : 's'} · <span data-testid="giro-seleccion-total">{pesos(vista.seleccionado)}</span>
          </span>
          <span className="bulk-sp" />
          <button className="bulkbtn" type="button" onClick={() => setSeleccion({})}>Quitar selección</button>
          <button
            className="bulkbtn"
            type="button"
            disabled={invalidas.length > 0}
            onClick={() => setModal('seleccion')}
            data-testid="btn-registrar-giro"
          >
            Registrar giro
          </button>
        </div>
      )}

      {d.cuotas.length === 0 ? (
        <div className="card empty" data-testid="por-pagar-sin-cuotas">No hay cuotas por girar a esta aseguradora</div>
      ) : (
        <div className="card tblwrap">
          <table className="tbl tbl-pol tbl-cob">
            <thead>
              <tr>
                <th style={{ width: 38 }}>
                  <input
                    type="checkbox"
                    className="ck"
                    aria-label="Seleccionar todas las cuotas"
                    data-testid="giro-sel-todas"
                    checked={todas}
                    disabled={elegibles.length === 0}
                    onChange={(e) => alternarTodas(e.target.checked)}
                  />
                </th>
                <th>Póliza y cliente</th>
                <th>Cuota</th>
                <th>Pago y recibo</th>
                <th>Recibido</th>
                <th>Girado</th>
                <th>Pendiente</th>
                <th style={{ width: 130 }}>A girar</th>
              </tr>
            </thead>
            <tbody>
              {d.cuotas.map((c) => {
                const marcada = c.cuota_id in seleccion;
                const texto = seleccion[c.cuota_id] ?? '';
                const malo = marcada && !valorValido(texto, c.pendiente);
                return (
                  <tr key={c.cuota_id} className={marcada ? 'sel' : undefined} data-testid="giro-cuota">
                    <td>
                      <input
                        type="checkbox"
                        className="ck"
                        aria-label={c.a_favor ? `Saldo a favor ${c.poliza_numero} ${c.etiqueta}` : `Seleccionar ${c.poliza_numero} cuota ${c.etiqueta}`}
                        data-testid="giro-casilla"
                        checked={c.a_favor || marcada}
                        disabled={c.a_favor}
                        onChange={() => alternar(c)}
                      />
                    </td>
                    <td>
                      <Link to={`/polizas/${c.poliza_id}?tab=cobros`} className="pnum mono" data-testid="giro-cuota-poliza">{c.poliza_numero}</Link>
                      <div className="cli-doc">{c.cliente}</div>
                    </td>
                    <td data-testid="giro-cuota-etiqueta">{c.etiqueta}</td>
                    <td className="nowrap">
                      {fechaDeDia(c.fecha_pago)}
                      <div className="cli-doc mono">{c.recibos.join(', ') || 'Sin recibo'}</div>
                    </td>
                    <td className="money">{pesosConSigno(c.recibido)}</td>
                    <td className="money" data-testid="giro-cuota-girado">{pesosConSigno(c.girado)}</td>
                    <td className="money" data-testid="giro-cuota-pendiente">
                      {pesosConSigno(c.pendiente)}
                      {d.aseguradora.gira_neto && c.comision !== null && Number(c.comision) !== 0 && (
                        <div className="cli-doc" data-testid="giro-cuota-comision">Comisión {pesosConSigno(c.comision)}</div>
                      )}
                    </td>
                    <td>
                      {c.a_favor ? (
                        <span className="hint" data-testid="giro-cuota-a-favor">Saldo a favor · se descuenta</span>
                      ) : marcada ? (
                        <>
                          <input
                            className={`inp money${malo ? ' err' : ''}`}
                            style={{ height: 32, width: 116 }}
                            inputMode="decimal"
                            aria-label={`Valor a girar de ${c.poliza_numero} cuota ${c.etiqueta}`}
                            aria-invalid={malo || undefined}
                            value={texto}
                            onChange={(e) => setSeleccion((s) => ({ ...s, [c.cuota_id]: e.target.value }))}
                            data-testid="giro-cuota-valor"
                          />
                          {malo && <div className="hint err">Entre $ 1 y {pesos(c.pendiente)}</div>}
                        </>
                      ) : (
                        <span className="hint">—</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {modal !== null && (
        <ModalGiro
          detalle={d}
          seleccion={modal === 'todo' ? Object.fromEntries(elegibles.map((c) => [c.cuota_id, c.pendiente])) : montos(seleccion)}
          todo={modal === 'todo'}
          onCerrar={() => setModal(null)}
          onListo={(giroId) => navigate(`/cobros/giros/${giroId}`)}
        />
      )}
    </>
  );
}

/** Los textos de la selección como montos del API ("40000"); los ilegibles quedan fuera. */
function montos(seleccion: Record<number, string>): Record<number, string> {
  const salida: Record<number, string> = {};
  for (const [id, texto] of Object.entries(seleccion)) {
    const monto = montoDeEntrada(texto);
    if (monto !== null) salida[Number(id)] = monto;
  }
  return salida;
}

function Resumen({ detalle: d }: { detalle: DetallePorPagar }) {
  const t = d.totales;
  // HU-020 RN-2: sin `comisiones.ver` la comisión llega en null y su tarjeta no se muestra.
  const tarjetas = [
    { etiqueta: `Por girar · ${t.cuotas} cuota${t.cuotas === 1 ? '' : 's'}`, valor: t.por_girar, testid: 'detalle-por-girar' },
    { etiqueta: 'Saldo a favor de AMER', valor: t.a_favor, testid: 'detalle-a-favor' },
    ...(t.comision === null
      ? []
      : [{ etiqueta: d.aseguradora.gira_neto ? 'Comisión a descontar' : 'Comisión (no gira neto)', valor: `-${t.comision}`, testid: 'detalle-comision' }]),
    { etiqueta: d.aseguradora.gira_neto ? 'Saldo neto a girar (sin comisión)' : 'Saldo neto a girar', valor: t.neto, testid: 'detalle-neto' },
  ];
  return (
    <div className="kpis" style={{ gridTemplateColumns: `repeat(${tarjetas.length}, 1fr)` }}>
      {tarjetas.map((k) => (
        <div key={k.testid} className="card kpi">
          <div className="kpi-num money" style={{ fontSize: 21 }} data-testid={k.testid}>{pesosConSigno(k.valor)}</div>
          <div className="kpi-lbl">{k.etiqueta}</div>
        </div>
      ))}
    </div>
  );
}

function ModalGiro({
  detalle: d,
  seleccion,
  todo,
  onCerrar,
  onListo,
}: {
  detalle: DetallePorPagar;
  seleccion: Record<number, string>;
  todo: boolean;
  onCerrar: () => void;
  onListo: (giroId: number) => void;
}) {
  const [fecha, setFecha] = useState(hoyIso());
  const [medio, setMedio] = useState<MedioGiro | ''>('transferencia');
  const [referencia, setReferencia] = useState('');
  const [observacion, setObservacion] = useState('');
  const [errores, setErrores] = useState<ErroresFormulario>(SIN_ERRORES);
  const [guardando, setGuardando] = useState(false);
  const vista = previsualizarGiro(d.cuotas, seleccion, d.aseguradora.gira_neto);

  async function guardar() {
    setGuardando(true);
    setErrores(SIN_ERRORES);
    try {
      const giro = await registrarGiro({
        aseguradora_id: d.aseguradora.id,
        fecha,
        medio,
        referencia,
        observacion,
        todo,
        cuotas: todo ? [] : Object.entries(seleccion).map(([id, valor]) => ({ cuota_id: Number(id), valor })),
      });
      onListo(giro.id);
    } catch (fallo) {
      setErrores(erroresDe(fallo));
      setGuardando(false);
    }
  }

  const e = errores.campos;
  return (
    <Modal title={`${todo ? 'Girar todo lo pendiente' : 'Registrar giro'} · ${d.aseguradora.nombre}`} onClose={onCerrar}>
      {errores.general !== null && <AvisoError mensaje={errores.general} testid="giro-error" />}
      {e.cuotas !== undefined && <AvisoError mensaje={e.cuotas} testid="giro-error-cuotas" />}
      <div className="kv" style={{ padding: '8px 0' }}>
        <span className="k">Cuotas ({vista.cuotas})</span>
        <span className="v money" data-testid="giro-modal-seleccionado">{pesos(vista.seleccionado)}</span>
      </div>
      {vista.aFavor !== 0 && (
        <div className="kv" style={{ padding: '8px 0' }}>
          <span className="k">Saldo a favor descontado</span>
          <span className="v money" data-testid="giro-modal-a-favor">{pesosConSigno(vista.aFavor)}</span>
        </div>
      )}
      {d.aseguradora.gira_neto && d.totales.comision !== null && (
        <div className="kv" style={{ padding: '8px 0' }}>
          <span className="k">Comisión de la agencia (gira neto)</span>
          <span className="v money" data-testid="giro-modal-comision">{pesosConSigno(-vista.comision)}</span>
        </div>
      )}
      <div className="kv" style={{ padding: '8px 0', marginBottom: 12 }}>
        <span className="k" style={{ fontWeight: 700, color: 'var(--ink)' }}>
          Valor del giro{d.aseguradora.gira_neto && d.totales.comision === null ? ' (neto de comisión)' : ''}
        </span>
        <span className="v money" data-testid="giro-modal-valor">{pesosConSigno(vista.valor)}</span>
      </div>
      <div className="fgrid">
        <div className="field">
          <label className="lbl" htmlFor="giro-fecha">Fecha <span className="req">*</span></label>
          <input
            id="giro-fecha"
            className="inp"
            type="date"
            max={hoyIso()}
            value={fecha}
            onChange={(ev) => setFecha(ev.target.value)}
            aria-invalid={e.fecha !== undefined}
            aria-describedby={e.fecha !== undefined ? 'giro-fecha-error' : undefined}
            data-testid="giro-fecha"
          />
          <ErrorCampo id="giro-fecha" mensaje={e.fecha} />
        </div>
        <div className="field">
          <label className="lbl" htmlFor="giro-medio">Medio <span className="req">*</span></label>
          <select
            id="giro-medio"
            className="inp"
            value={medio}
            onChange={(ev) => setMedio(ev.target.value as MedioGiro)}
            aria-invalid={e.medio !== undefined}
            data-testid="giro-medio"
          >
            {MEDIOS_GIRO.map((m) => <option key={m.valor} value={m.valor}>{m.texto}</option>)}
          </select>
          <ErrorCampo id="giro-medio" mensaje={e.medio} />
        </div>
        <div className="field full">
          <label className="lbl" htmlFor="giro-referencia">Referencia <span className="req">*</span></label>
          <input
            id="giro-referencia"
            className="inp"
            maxLength={120}
            placeholder="Nº de la transferencia o del soporte"
            value={referencia}
            onChange={(ev) => setReferencia(ev.target.value)}
            aria-invalid={e.referencia !== undefined}
            aria-describedby={e.referencia !== undefined ? 'giro-referencia-error' : undefined}
            data-testid="giro-referencia"
          />
          <ErrorCampo id="giro-referencia" mensaje={e.referencia} />
        </div>
        <div className="field full">
          <label className="lbl" htmlFor="giro-observacion">Observación</label>
          <textarea
            id="giro-observacion"
            className="inp"
            rows={2}
            maxLength={300}
            value={observacion}
            onChange={(ev) => setObservacion(ev.target.value)}
            data-testid="giro-observacion"
          />
        </div>
      </div>
      <PieModal onCancelar={onCerrar} onGuardar={guardar} guardando={guardando} texto="Registrar giro" testId="btn-confirmar-giro" />
    </Modal>
  );
}
