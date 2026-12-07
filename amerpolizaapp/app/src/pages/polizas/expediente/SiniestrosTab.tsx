/**
 * HU-030 — pestaña "Siniestros" del detalle de la póliza.
 *
 * HU-053: columnas «N.º radicado» y «Observación» (qué ha pasado en la gestión). Quien edita la
 * póliza las cambia desde la fila; cada cambio queda con quién y cuándo en «Historial de la
 * gestión» y en la actividad de la póliza.
 */

import { useState } from 'react';
import { ApiError } from '../../../api/client';
import { haceCuanto } from '../../../api/clientes';
import {
  actualizarGestionSiniestro,
  cambiarEstadoSiniestro,
  erroresDe,
  estadosDeSiniestro,
  fechaIso,
  hoyIso,
  listarSiniestros,
  MAX_OBSERVACION_SINIESTRO,
  MAX_RADICADO,
  montoDeEntrada,
  registrarSiniestro,
  SIN_ERRORES,
  type ErroresFormulario,
  type Siniestro,
} from '../../../api/expediente';
import { useConsulta } from '../../../api/useConsulta';
import Modal from '../../../components/ui/Modal';
import { pesos } from '../../../data/helpers';
import { AvisoError, EncabezadoPestana, ErrorCampo, PieModal } from './comun';

type Props = {
  polizaId: number;
  /** HU-030 D4: registrar y cambiar el estado exigen poder editar la póliza. */
  puedeEditar: boolean;
  alCambiar: () => void;
};

/** Etiqueta con el color configurado del estado (CA-2): fondo tenue y texto del color. */
export function EtiquetaEstado({ nombre, color, testId }: { nombre: string; color: string; testId?: string }) {
  return (
    <span
      className="badge"
      style={{ background: `color-mix(in srgb, ${color} 14%, transparent)`, color }}
      data-testid={testId}
      data-color={color}
    >
      <span className="b-dot" style={{ background: color }} />
      {nombre}
    </span>
  );
}

export default function SiniestrosTab({ polizaId, puedeEditar, alCambiar }: Props) {
  const siniestros = useConsulta((signal) => listarSiniestros(polizaId, signal), [polizaId]);
  const estados = useConsulta((signal) => estadosDeSiniestro(signal), []);
  const [abierto, setAbierto] = useState(false);
  const [errorEstado, setErrorEstado] = useState<string | null>(null);
  const [gestionando, setGestionando] = useState<Siniestro | null>(null);

  async function cambiar(s: Siniestro, estadoId: number) {
    setErrorEstado(null);
    try {
      await cambiarEstadoSiniestro(s.id, estadoId);
      siniestros.recargar();
      alCambiar();
    } catch (fallo) {
      setErrorEstado(fallo instanceof Error ? fallo.message : 'No se pudo cambiar el estado');
    }
  }

  return (
    <div className="card" data-testid="siniestros">
      <EncabezadoPestana titulo="Siniestros de la póliza">
        {puedeEditar && (
          <button className="btn btn-pri btn-sm" type="button" onClick={() => setAbierto(true)} data-testid="btn-registrar-siniestro">
            Registrar siniestro
          </button>
        )}
      </EncabezadoPestana>
      {errorEstado !== null && (
        <div style={{ margin: '10px 18px 0' }}>
          <AvisoError mensaje={errorEstado} testid="siniestro-estado-error" />
        </div>
      )}
      {siniestros.error !== null ? (
        <div className="empty">{siniestros.error.message}</div>
      ) : siniestros.datos === null ? (
        <div className="empty">Cargando siniestros…</div>
      ) : siniestros.datos.length === 0 ? (
        <div className="empty" data-testid="siniestros-vacio">Esta póliza no tiene siniestros</div>
      ) : (
        <div className="tblwrap">
          <table className="tbl">
            <thead>
              <tr>
                <th>N.º</th>
                <th>Ocurrencia</th>
                <th>Descripción</th>
                <th>N.º radicado</th>
                <th>Observación</th>
                <th>Valor reclamado</th>
                <th>Estado</th>
                <th>Último cambio</th>
                <th aria-label="Acciones" />
              </tr>
            </thead>
            <tbody>
              {siniestros.datos.map((s) => (
                <tr key={s.id} className="prow" data-testid="siniestro-fila">
                  <td className="mono">{s.numero}</td>
                  <td>
                    {fechaIso(s.fecha_ocurrencia)}
                    {s.fuera_de_vigencia && <div className="hint" data-testid="siniestro-fuera-vigencia">Fuera de la vigencia</div>}
                  </td>
                  <td>{s.descripcion}</td>
                  <td className="mono" data-testid="siniestro-radicado">{s.numero_radicado || '—'}</td>
                  <td style={{ maxWidth: 240 }}>
                    <Observacion texto={s.observacion} />
                  </td>
                  <td className="money">{pesos(s.valor_reclamado)}</td>
                  <td>
                    <EtiquetaEstado nombre={s.estado.nombre} color={s.estado.color} testId="siniestro-estado" />
                    {puedeEditar && (
                      <div style={{ marginTop: 6 }}>
                        <select
                          className="sel"
                          aria-label={`Cambiar el estado del siniestro ${s.numero}`}
                          value=""
                          onChange={(ev) => ev.target.value && cambiar(s, Number(ev.target.value))}
                          data-testid="siniestro-cambiar-estado"
                        >
                          <option value="">Cambiar estado…</option>
                          {(estados.datos ?? [])
                            .filter((e) => e.id !== s.estado.id)
                            .map((e) => (
                              <option key={e.id} value={e.id}>{e.nombre}</option>
                            ))}
                        </select>
                      </div>
                    )}
                  </td>
                  <td data-testid="siniestro-ultimo-cambio">
                    {s.cambios[0] ? (
                      <>
                        <div>{s.cambios[0].usuario ?? '—'}</div>
                        <div className="hint">{haceCuanto(s.cambios[0].fecha)}</div>
                      </>
                    ) : (
                      '—'
                    )}
                  </td>
                  <td>
                    <div className="rowact" style={{ opacity: 1 }}>
                      <button
                        className="actbtn"
                        type="button"
                        aria-label={`${puedeEditar ? 'Editar' : 'Ver'} la gestión del siniestro ${s.numero}`}
                        title={puedeEditar ? 'Radicado y observación' : 'Historial de la gestión'}
                        onClick={() => setGestionando(s)}
                        data-testid="siniestro-gestion"
                      >
                        {puedeEditar ? (
                          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z" />
                          </svg>
                        ) : (
                          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                            <circle cx="12" cy="12" r="3" />
                          </svg>
                        )}
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {gestionando !== null && (
        <ModalGestion
          siniestro={gestionando}
          puedeEditar={puedeEditar}
          onCerrar={() => setGestionando(null)}
          onListo={() => {
            setGestionando(null);
            siniestros.recargar();
            alCambiar();
          }}
        />
      )}
      {abierto && (
        <ModalSiniestro
          polizaId={polizaId}
          onCerrar={() => setAbierto(false)}
          onListo={() => {
            setAbierto(false);
            siniestros.recargar();
            alCambiar();
          }}
        />
      )}
    </div>
  );
}

function ModalSiniestro({ polizaId, onCerrar, onListo }: { polizaId: number; onCerrar: () => void; onListo: () => void }) {
  const [fecha, setFecha] = useState(hoyIso());
  const [descripcion, setDescripcion] = useState('');
  const [valor, setValor] = useState('');
  const [radicado, setRadicado] = useState('');
  const [errores, setErrores] = useState<ErroresFormulario>(SIN_ERRORES);
  const [guardando, setGuardando] = useState(false);
  // CA-3: el backend advierte la ocurrencia fuera de la vigencia y exige confirmación explícita.
  const [advertencia, setAdvertencia] = useState<string | null>(null);

  async function guardar(confirmar = false) {
    setGuardando(true);
    setErrores(SIN_ERRORES);
    try {
      await registrarSiniestro(polizaId, {
        fecha_ocurrencia: fecha,
        descripcion,
        valor_reclamado: montoDeEntrada(valor),
        confirmar_fuera_de_vigencia: confirmar,
        numero_radicado: radicado.trim(),
      });
      onListo();
    } catch (fallo) {
      if (fallo instanceof ApiError && fallo.codigo === 'fuera_de_vigencia') {
        setAdvertencia(fallo.message);
      } else {
        setErrores(erroresDe(fallo));
      }
    } finally {
      setGuardando(false);
    }
  }

  if (advertencia !== null) {
    return (
      <Modal title="Ocurrencia fuera de la vigencia" onClose={onCerrar}>
        <p style={{ fontSize: 13.5, color: 'var(--ink2)' }} data-testid="siniestro-advertencia">{advertencia}</p>
        <div style={{ display: 'flex', gap: 10, marginTop: 8 }}>
          <button className="btn" style={{ flex: 1 }} type="button" onClick={() => setAdvertencia(null)} data-testid="btn-revisar-siniestro">
            Revisar la fecha
          </button>
          <button
            className="btn btn-pri"
            style={{ flex: 2, justifyContent: 'center' }}
            type="button"
            disabled={guardando}
            onClick={() => guardar(true)}
            data-testid="btn-confirmar-siniestro"
          >
            Registrar de todos modos
          </button>
        </div>
      </Modal>
    );
  }

  const e = errores.campos;
  return (
    <Modal title="Registrar siniestro" onClose={onCerrar}>
      {errores.general !== null && <AvisoError mensaje={errores.general} testid="siniestro-error" />}
      <div className="fgrid">
        <div className="field">
          <label className="lbl" htmlFor="siniestro-fecha">Fecha de ocurrencia <span className="req">*</span></label>
          <input
            id="siniestro-fecha"
            className="inp"
            type="date"
            max={hoyIso()}
            value={fecha}
            onChange={(ev) => setFecha(ev.target.value)}
            aria-invalid={e.fecha_ocurrencia !== undefined}
            aria-describedby={e.fecha_ocurrencia !== undefined ? 'siniestro-fecha-error' : undefined}
            data-testid="siniestro-fecha"
          />
          <ErrorCampo id="siniestro-fecha" mensaje={e.fecha_ocurrencia} />
        </div>
        <div className="field">
          <label className="lbl" htmlFor="siniestro-valor">Valor reclamado <span className="req">*</span></label>
          <input
            id="siniestro-valor"
            className="inp money"
            inputMode="decimal"
            value={valor}
            onChange={(ev) => setValor(ev.target.value)}
            aria-invalid={e.valor_reclamado !== undefined}
            aria-describedby={e.valor_reclamado !== undefined ? 'siniestro-valor-error' : undefined}
            data-testid="siniestro-valor"
          />
          <ErrorCampo id="siniestro-valor" mensaje={e.valor_reclamado} />
        </div>
        <div className="field">
          <label className="lbl" htmlFor="siniestro-radicado">Número de radicado</label>
          <input
            id="siniestro-radicado"
            className="inp mono"
            maxLength={MAX_RADICADO}
            placeholder="Opcional: si ya se radicó"
            value={radicado}
            onChange={(ev) => setRadicado(ev.target.value)}
            aria-invalid={e.numero_radicado !== undefined}
            aria-describedby={e.numero_radicado !== undefined ? 'siniestro-radicado-error' : undefined}
            data-testid="siniestro-radicado-nuevo"
          />
          <ErrorCampo id="siniestro-radicado" mensaje={e.numero_radicado} />
        </div>
        <div className="field full">
          <label className="lbl" htmlFor="siniestro-descripcion">Descripción <span className="req">*</span></label>
          <textarea
            id="siniestro-descripcion"
            className="inp"
            rows={3}
            maxLength={500}
            value={descripcion}
            onChange={(ev) => setDescripcion(ev.target.value)}
            aria-invalid={e.descripcion !== undefined}
            aria-describedby={e.descripcion !== undefined ? 'siniestro-descripcion-error' : undefined}
            data-testid="siniestro-descripcion"
          />
          <ErrorCampo id="siniestro-descripcion" mensaje={e.descripcion} />
        </div>
      </div>
      <PieModal onCancelar={onCerrar} onGuardar={() => guardar(false)} guardando={guardando} texto="Registrar siniestro" testId="btn-guardar-siniestro" />
    </Modal>
  );
}

/** Observaciones más largas que esto se recortan en la tabla con «Ver más». */
const LARGO_VISIBLE = 80;

/** HU-053: la observación en la tabla: recortada, con el texto completo al pasar o al expandir. */
function Observacion({ texto }: { texto: string }) {
  const [expandida, setExpandida] = useState(false);
  if (texto.trim() === '') return <span data-testid="siniestro-observacion">—</span>;
  const larga = texto.length > LARGO_VISIBLE;
  return (
    <div>
      <div
        title={texto}
        style={
          expandida
            ? { whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }
            : { overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }
        }
        data-testid="siniestro-observacion"
      >
        {texto}
      </div>
      {larga && (
        <button
          className="upz-link"
          type="button"
          style={{ fontSize: 12, fontWeight: 600 }}
          aria-expanded={expandida}
          onClick={() => setExpandida((v) => !v)}
          data-testid="siniestro-observacion-ver"
        >
          {expandida ? 'Ver menos' : 'Ver más'}
        </button>
      )}
    </div>
  );
}

/** HU-053: número de radicado y observación de la gestión, con su historial de cambios. */
function ModalGestion({
  siniestro,
  puedeEditar,
  onCerrar,
  onListo,
}: {
  siniestro: Siniestro;
  puedeEditar: boolean;
  onCerrar: () => void;
  onListo: () => void;
}) {
  const [radicado, setRadicado] = useState(siniestro.numero_radicado);
  const [observacion, setObservacion] = useState(siniestro.observacion);
  const [errores, setErrores] = useState<ErroresFormulario>(SIN_ERRORES);
  const [guardando, setGuardando] = useState(false);

  async function guardar() {
    const cambios: { numero_radicado?: string; observacion?: string } = {};
    if (radicado.trim() !== siniestro.numero_radicado) cambios.numero_radicado = radicado.trim();
    if (observacion.trim() !== siniestro.observacion) cambios.observacion = observacion.trim();
    if (Object.keys(cambios).length === 0) {
      onCerrar();
      return;
    }
    setGuardando(true);
    setErrores(SIN_ERRORES);
    try {
      await actualizarGestionSiniestro(siniestro.id, cambios);
      onListo();
    } catch (fallo) {
      setErrores(erroresDe(fallo));
      setGuardando(false);
    }
  }

  const e = errores.campos;
  return (
    <Modal title={`Gestión del siniestro N.º ${siniestro.numero}`} onClose={onCerrar}>
      {errores.general !== null && <AvisoError mensaje={errores.general} testid="siniestro-gestion-error" />}
      <div className="fgrid">
        <div className="field full">
          <label className="lbl" htmlFor="gestion-radicado">Número de radicado</label>
          <input
            id="gestion-radicado"
            className="inp mono"
            maxLength={MAX_RADICADO}
            value={radicado}
            onChange={(ev) => setRadicado(ev.target.value)}
            disabled={!puedeEditar}
            aria-invalid={e.numero_radicado !== undefined}
            aria-describedby={e.numero_radicado !== undefined ? 'gestion-radicado-error' : undefined}
            data-testid="gestion-radicado"
          />
          <ErrorCampo id="gestion-radicado" mensaje={e.numero_radicado} />
        </div>
        <div className="field full">
          <label className="lbl" htmlFor="gestion-observacion">Observación</label>
          <textarea
            id="gestion-observacion"
            className="inp"
            rows={5}
            maxLength={MAX_OBSERVACION_SINIESTRO}
            placeholder="Qué ha pasado en la gestión: llamadas, documentos pedidos, respuesta de la aseguradora…"
            value={observacion}
            onChange={(ev) => setObservacion(ev.target.value)}
            disabled={!puedeEditar}
            aria-invalid={e.observacion !== undefined}
            aria-describedby={e.observacion !== undefined ? 'gestion-observacion-error' : 'gestion-observacion-cuenta'}
            data-testid="gestion-observacion"
          />
          <span className="hint" id="gestion-observacion-cuenta">
            {observacion.length} / {MAX_OBSERVACION_SINIESTRO}
          </span>
          <ErrorCampo id="gestion-observacion" mensaje={e.observacion} />
        </div>
      </div>
      <div style={{ marginTop: 12 }} data-testid="gestion-historial">
        <div className="lbl">Historial de la gestión</div>
        {siniestro.ediciones.length === 0 ? (
          <p className="hint" style={{ margin: '4px 0 0' }}>Sin cambios registrados.</p>
        ) : (
          <div style={{ maxHeight: 200, overflowY: 'auto' }}>
            {siniestro.ediciones.map((ed) => (
              <div key={ed.id} className="trow" style={{ alignItems: 'flex-start', gap: 12 }} data-testid="gestion-edicion">
                <div style={{ minWidth: 0, flex: 1 }}>
                  <div style={{ fontSize: 12.5, fontWeight: 600 }}>{ed.campo_texto}</div>
                  <div style={{ fontSize: 12.5, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>
                    {ed.despues || <span className="hint">(vacío)</span>}
                  </div>
                  {ed.antes && (
                    <div className="hint" style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>
                      Antes: {ed.antes}
                    </div>
                  )}
                </div>
                <div className="hint" style={{ textAlign: 'right', flexShrink: 0 }}>
                  <div>{ed.usuario ?? '—'}</div>
                  <div>{haceCuanto(ed.fecha)}</div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
      {puedeEditar ? (
        <PieModal onCancelar={onCerrar} onGuardar={guardar} guardando={guardando} texto="Guardar gestión" testId="btn-guardar-gestion" />
      ) : (
        <div style={{ display: 'flex', marginTop: 14 }}>
          <button className="btn" style={{ flex: 1 }} type="button" onClick={onCerrar}>
            Cerrar
          </button>
        </div>
      )}
    </Modal>
  );
}
