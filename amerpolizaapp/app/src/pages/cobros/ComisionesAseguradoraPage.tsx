/**
 * HU-036 — comisiones por cobrar a una aseguradora, por póliza y cuota
 * (`/cobros/comisiones/:aseguradoraId`).
 *
 * Cada cuota con lo pagado que causa la comisión (AMER o aseguradora directo), la causada (bruta,
 * retenciones y neta), la cobrada (pagos y giros netos) y el saldo por cobrar, con casilla y valor
 * a cobrar editable (pago parcial, CA-3). Las cobradas de más (recibo anulado después de cobrar,
 * D5) se descuentan siempre y no se eligen. «Registrar pago» (lo seleccionado) o «Registrar todo lo
 * pendiente» (con el valor recibido editable: se aplica de lo más antiguo a lo más nuevo) abren el
 * modal; al registrar se abre el comprobante.
 */

import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  obtenerDetalleComisiones,
  previsualizarPagoComision,
  registrarPagoComision,
  type CuotaComision,
  type DetalleComisiones,
} from '../../api/comisionesPorCobrar';
import { erroresDe, hoyIso, montoDeEntrada, SIN_ERRORES, type ErroresFormulario } from '../../api/expediente';
import { MEDIOS_GIRO, type MedioGiro, valorValido } from '../../api/giros';
import { fechaDeDia } from '../../api/polizas';
import { pesosConSigno } from '../../api/recibos';
import { useConsulta } from '../../api/useConsulta';
import Modal from '../../components/ui/Modal';
import { pesos } from '../../data/helpers';
import { AvisoError, ErrorCampo, PieModal } from '../polizas/expediente/comun';

const FORMATO = new Intl.NumberFormat('es-CO', { maximumFractionDigits: 2 });

/** Texto de un valor editable: "10.000" (o "10.000,5"). */
const textoDe = (valor: string | number) => FORMATO.format(Number(valor));

export default function ComisionesAseguradoraPage() {
  const { aseguradoraId } = useParams<{ aseguradoraId: string }>();
  const navigate = useNavigate();
  const id = Number(aseguradoraId);
  const valido = Number.isInteger(id) && id > 0;
  const [saldadas, setSaldadas] = useState(false);
  const { datos: d, error } = useConsulta((signal) => obtenerDetalleComisiones(id, saldadas, signal), [id, saldadas], { activa: valido });
  const [seleccion, setSeleccion] = useState<Record<number, string>>({});
  const [modal, setModal] = useState<'seleccion' | 'todo' | null>(null);

  if (!valido || error?.estado === 404) {
    return (
      <div className="card empty" data-testid="comisiones-no-encontrada">
        Aseguradora no encontrada
        <div style={{ marginTop: 12 }}>
          <Link to="/cobros/comisiones" className="btn btn-sm">Volver a Comisiones por cobrar</Link>
        </div>
      </div>
    );
  }
  if (error !== null) return <div className="card empty">{error.message}</div>;
  if (d === null) return <div className="card empty">Cargando…</div>;

  const elegibles = d.cuotas.filter((c) => Number(c.por_cobrar) > 0);
  const marcadas = elegibles.filter((c) => c.cuota_id in seleccion);
  const todas = elegibles.length > 0 && marcadas.length === elegibles.length;
  const invalidas = marcadas.filter((c) => !valorValido(seleccion[c.cuota_id], c.por_cobrar));
  const vista = previsualizarPagoComision(d.cuotas, montos(seleccion));

  function alternar(c: CuotaComision) {
    setSeleccion((s) => {
      const siguiente = { ...s };
      if (c.cuota_id in siguiente) delete siguiente[c.cuota_id];
      else siguiente[c.cuota_id] = textoDe(c.por_cobrar);
      return siguiente;
    });
  }

  function alternarTodas(marcar: boolean) {
    setSeleccion(marcar ? Object.fromEntries(elegibles.map((c) => [c.cuota_id, textoDe(c.por_cobrar)])) : {});
  }

  return (
    <>
      <div className="det-back" onClick={() => navigate('/cobros/comisiones')} role="link" data-testid="btn-volver-comisiones">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        Volver a Comisiones por cobrar
      </div>
      <div className="pagehd">
        <div>
          <h1 className="h1" data-testid="comisiones-nombre">{d.aseguradora.nombre}</h1>
          <p className="psub">
            NIT {d.aseguradora.nit}
            {d.aseguradora.gira_neto && <> · Gira neto: la comisión de sus giros cuenta como cobrada</>}
          </p>
        </div>
        <button
          className="btn btn-pri"
          type="button"
          disabled={!d.puede_registrar}
          onClick={() => setModal('todo')}
          data-testid="btn-cobrar-todo"
        >
          Registrar todo lo pendiente
        </button>
      </div>

      <Resumen detalle={d} />

      <div className="toolbar">
        <div className="h1" style={{ fontSize: 16 }}>Comisiones por póliza y cuota</div>
        <div style={{ flex: 1 }} />
        <label className="hint" style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12.5 }}>
          <input
            type="checkbox"
            className="ck"
            checked={saldadas}
            onChange={(e) => {
              setSaldadas(e.target.checked);
              setSeleccion({});
            }}
            data-testid="comisiones-ver-saldadas"
          />
          Mostrar también las cuotas cobradas
        </label>
      </div>

      {marcadas.length > 0 && (
        <div className="bulkbar" data-testid="comision-seleccion">
          <span className="bulk-n">
            {marcadas.length} cuota{marcadas.length === 1 ? '' : 's'} · <span data-testid="comision-seleccion-total">{pesos(vista.seleccionado)}</span>
          </span>
          <span className="bulk-sp" />
          <button className="bulkbtn" type="button" onClick={() => setSeleccion({})}>Quitar selección</button>
          <button
            className="bulkbtn"
            type="button"
            disabled={invalidas.length > 0}
            onClick={() => setModal('seleccion')}
            data-testid="btn-registrar-pago-comision"
          >
            Registrar pago
          </button>
        </div>
      )}

      {d.cuotas.length === 0 ? (
        <div className="card empty" data-testid="comisiones-sin-cuotas">No hay comisiones por cobrar a esta aseguradora</div>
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
                    data-testid="comision-sel-todas"
                    checked={todas}
                    disabled={elegibles.length === 0}
                    onChange={(e) => alternarTodas(e.target.checked)}
                  />
                </th>
                <th>Póliza y cliente</th>
                <th>Cuota</th>
                <th>Pagado</th>
                <th>Causada</th>
                <th>Cobrada</th>
                <th>Por cobrar</th>
                <th style={{ width: 130 }}>A cobrar</th>
              </tr>
            </thead>
            <tbody>
              {d.cuotas.map((c) => {
                const pendiente = Number(c.por_cobrar);
                const elegible = pendiente > 0;
                const marcada = c.cuota_id in seleccion;
                const texto = seleccion[c.cuota_id] ?? '';
                const malo = marcada && !valorValido(texto, c.por_cobrar);
                return (
                  <tr key={c.cuota_id} className={marcada ? 'sel' : undefined} data-testid="comision-cuota">
                    <td>
                      <input
                        type="checkbox"
                        className="ck"
                        aria-label={c.cobrado_de_mas ? `Cobrado de más ${c.poliza_numero} ${c.etiqueta}` : `Seleccionar ${c.poliza_numero} cuota ${c.etiqueta}`}
                        data-testid="comision-casilla"
                        checked={c.cobrado_de_mas || marcada}
                        disabled={!elegible}
                        onChange={() => alternar(c)}
                      />
                    </td>
                    <td>
                      <Link to={`/polizas/${c.poliza_id}?tab=cobros`} className="pnum mono" data-testid="comision-cuota-poliza">{c.poliza_numero}</Link>
                      <div className="cli-doc">{c.cliente}</div>
                    </td>
                    <td data-testid="comision-cuota-etiqueta">{c.etiqueta}</td>
                    <td className="money">
                      {pesosConSigno(c.pagado)}
                      <div className="cli-doc">
                        {c.fecha_pago === null ? '—' : fechaDeDia(c.fecha_pago)} · {c.vias.join(' y ') || '—'}
                      </div>
                    </td>
                    <td className="money" data-testid="comision-cuota-causada">
                      {pesosConSigno(c.causada)}
                      {Number(c.retenciones) !== 0 && (
                        <div className="cli-doc">Bruta {pesosConSigno(c.bruta)} · Ret. {pesosConSigno(c.retenciones)}</div>
                      )}
                    </td>
                    <td className="money" data-testid="comision-cuota-cobrada">
                      {pesosConSigno(c.cobrada)}
                      {Number(c.cobrada_giros) !== 0 && <div className="cli-doc">En giros {pesosConSigno(c.cobrada_giros)}</div>}
                    </td>
                    <td className="money" data-testid="comision-cuota-por-cobrar">{pesosConSigno(c.por_cobrar)}</td>
                    <td>
                      {c.cobrado_de_mas ? (
                        <span className="hint" data-testid="comision-cuota-de-mas">Cobrado de más · se descuenta</span>
                      ) : marcada ? (
                        <>
                          <input
                            className={`inp money${malo ? ' err' : ''}`}
                            style={{ height: 32, width: 116 }}
                            inputMode="decimal"
                            aria-label={`Valor a cobrar de ${c.poliza_numero} cuota ${c.etiqueta}`}
                            aria-invalid={malo || undefined}
                            value={texto}
                            onChange={(e) => setSeleccion((s) => ({ ...s, [c.cuota_id]: e.target.value }))}
                            data-testid="comision-cuota-valor"
                          />
                          {malo && <div className="hint err">Entre $ 1 y {pesos(c.por_cobrar)}</div>}
                        </>
                      ) : (
                        <span className="hint">{elegible ? '—' : 'Cobrada'}</span>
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
        <ModalPagoComision
          detalle={d}
          seleccion={modal === 'todo' ? Object.fromEntries(elegibles.map((c) => [c.cuota_id, c.por_cobrar])) : montos(seleccion)}
          todo={modal === 'todo'}
          onCerrar={() => setModal(null)}
          onListo={(pagoId) => navigate(`/cobros/pagos-comision/${pagoId}`)}
        />
      )}
    </>
  );
}

/** Los textos de la selección como montos del API ("4000"); los ilegibles quedan fuera. */
function montos(seleccion: Record<number, string>): Record<number, string> {
  const salida: Record<number, string> = {};
  for (const [id, texto] of Object.entries(seleccion)) {
    const monto = montoDeEntrada(texto);
    if (monto !== null) salida[Number(id)] = monto;
  }
  return salida;
}

function Resumen({ detalle: d }: { detalle: DetalleComisiones }) {
  const t = d.totales;
  const tarjetas = [
    { etiqueta: 'Comisión causada', valor: t.causada, testid: 'detalle-causada' },
    { etiqueta: Number(t.cobrada_giros) === 0 ? 'Cobrada' : `Cobrada (${pesosConSigno(t.cobrada_giros)} en giros netos)`, valor: t.cobrada, testid: 'detalle-cobrada' },
    { etiqueta: `Por cobrar · ${t.cuotas} cuota${t.cuotas === 1 ? '' : 's'}`, valor: t.por_cobrar, testid: 'detalle-por-cobrar' },
    { etiqueta: 'Cobrado de más (se descuenta)', valor: t.cobrado_de_mas, testid: 'detalle-de-mas' },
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

function ModalPagoComision({
  detalle: d,
  seleccion,
  todo,
  onCerrar,
  onListo,
}: {
  detalle: DetalleComisiones;
  seleccion: Record<number, string>;
  todo: boolean;
  onCerrar: () => void;
  onListo: (pagoId: number) => void;
}) {
  const vista = previsualizarPagoComision(d.cuotas, seleccion);
  const [fecha, setFecha] = useState(hoyIso());
  const [medio, setMedio] = useState<MedioGiro | ''>('transferencia');
  const [referencia, setReferencia] = useState('');
  const [retenciones, setRetenciones] = useState('');
  const [observacion, setObservacion] = useState('');
  const [recibido, setRecibido] = useState(textoDe(vista.valor));
  const [errores, setErrores] = useState<ErroresFormulario>(SIN_ERRORES);
  const [guardando, setGuardando] = useState(false);
  const montoRecibido = montoDeEntrada(recibido);
  const parcial = todo && montoRecibido !== null && Number(montoRecibido) !== vista.valor;

  async function guardar() {
    setGuardando(true);
    setErrores(SIN_ERRORES);
    try {
      const pago = await registrarPagoComision({
        aseguradora_id: d.aseguradora.id,
        fecha,
        medio,
        referencia,
        observacion,
        retenciones: montoDeEntrada(retenciones),
        todo,
        valor: parcial ? montoRecibido : null,
        cuotas: todo ? [] : Object.entries(seleccion).map(([id, valor]) => ({ cuota_id: Number(id), valor })),
      });
      onListo(pago.id);
    } catch (fallo) {
      setErrores(erroresDe(fallo));
      setGuardando(false);
    }
  }

  const e = errores.campos;
  return (
    <Modal title={`${todo ? 'Registrar todo lo pendiente' : 'Registrar pago de comisiones'} · ${d.aseguradora.nombre}`} onClose={onCerrar}>
      {errores.general !== null && <AvisoError mensaje={errores.general} testid="pago-comision-error" />}
      {e.cuotas !== undefined && <AvisoError mensaje={e.cuotas} testid="pago-comision-error-cuotas" />}
      <div className="kv" style={{ padding: '8px 0' }}>
        <span className="k">Cuotas ({vista.cuotas})</span>
        <span className="v money" data-testid="pago-comision-modal-seleccionado">{pesos(vista.seleccionado)}</span>
      </div>
      {vista.deMas !== 0 && (
        <div className="kv" style={{ padding: '8px 0' }}>
          <span className="k">Cobrado de más descontado</span>
          <span className="v money" data-testid="pago-comision-modal-de-mas">{pesosConSigno(vista.deMas)}</span>
        </div>
      )}
      <div className="kv" style={{ padding: '8px 0', marginBottom: 12 }}>
        <span className="k" style={{ fontWeight: 700, color: 'var(--ink)' }}>{todo ? 'Total por cobrar' : 'Valor del pago'}</span>
        <span className="v money" data-testid="pago-comision-modal-valor">{pesosConSigno(vista.valor)}</span>
      </div>
      <div className="fgrid">
        {todo && (
          <div className="field full">
            <label className="lbl" htmlFor="pago-comision-recibido">Valor recibido <span className="req">*</span></label>
            <input
              id="pago-comision-recibido"
              className="inp money"
              inputMode="decimal"
              value={recibido}
              onChange={(ev) => setRecibido(ev.target.value)}
              aria-invalid={e.valor !== undefined}
              aria-describedby={e.valor !== undefined ? 'pago-comision-recibido-error' : 'pago-comision-recibido-ayuda'}
              data-testid="pago-comision-recibido"
            />
            {e.valor === undefined && (
              <div className="hint" id="pago-comision-recibido-ayuda" style={{ fontSize: 12 }}>
                Si la aseguradora pagó menos, se aplica de la cuota pagada hace más tiempo a la más reciente.
              </div>
            )}
            <ErrorCampo id="pago-comision-recibido" mensaje={e.valor} />
          </div>
        )}
        <div className="field">
          <label className="lbl" htmlFor="pago-comision-fecha">Fecha <span className="req">*</span></label>
          <input
            id="pago-comision-fecha"
            className="inp"
            type="date"
            max={hoyIso()}
            value={fecha}
            onChange={(ev) => setFecha(ev.target.value)}
            aria-invalid={e.fecha !== undefined}
            aria-describedby={e.fecha !== undefined ? 'pago-comision-fecha-error' : undefined}
            data-testid="pago-comision-fecha"
          />
          <ErrorCampo id="pago-comision-fecha" mensaje={e.fecha} />
        </div>
        <div className="field">
          <label className="lbl" htmlFor="pago-comision-medio">Medio <span className="req">*</span></label>
          <select
            id="pago-comision-medio"
            className="inp"
            value={medio}
            onChange={(ev) => setMedio(ev.target.value as MedioGiro)}
            aria-invalid={e.medio !== undefined}
            data-testid="pago-comision-medio"
          >
            {MEDIOS_GIRO.map((m) => <option key={m.valor} value={m.valor}>{m.texto}</option>)}
          </select>
          <ErrorCampo id="pago-comision-medio" mensaje={e.medio} />
        </div>
        <div className="field">
          <label className="lbl" htmlFor="pago-comision-referencia">Referencia <span className="req">*</span></label>
          <input
            id="pago-comision-referencia"
            className="inp"
            maxLength={120}
            placeholder="Nº de la consignación o soporte"
            value={referencia}
            onChange={(ev) => setReferencia(ev.target.value)}
            aria-invalid={e.referencia !== undefined}
            aria-describedby={e.referencia !== undefined ? 'pago-comision-referencia-error' : undefined}
            data-testid="pago-comision-referencia"
          />
          <ErrorCampo id="pago-comision-referencia" mensaje={e.referencia} />
        </div>
        <div className="field">
          <label className="lbl" htmlFor="pago-comision-retenciones">Retenciones informadas</label>
          <input
            id="pago-comision-retenciones"
            className="inp money"
            inputMode="decimal"
            placeholder="0"
            value={retenciones}
            onChange={(ev) => setRetenciones(ev.target.value)}
            aria-invalid={e.retenciones !== undefined}
            aria-describedby={e.retenciones !== undefined ? 'pago-comision-retenciones-error' : undefined}
            data-testid="pago-comision-retenciones"
          />
          <ErrorCampo id="pago-comision-retenciones" mensaje={e.retenciones} />
        </div>
        <div className="field full">
          <label className="lbl" htmlFor="pago-comision-observacion">Observación</label>
          <textarea
            id="pago-comision-observacion"
            className="inp"
            rows={2}
            maxLength={300}
            value={observacion}
            onChange={(ev) => setObservacion(ev.target.value)}
            data-testid="pago-comision-observacion"
          />
        </div>
      </div>
      <PieModal onCancelar={onCerrar} onGuardar={guardar} guardando={guardando} texto="Registrar pago" testId="btn-confirmar-pago-comision" />
    </Modal>
  );
}
