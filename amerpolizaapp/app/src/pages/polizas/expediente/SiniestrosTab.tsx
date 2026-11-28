/** HU-030 — pestaña "Siniestros" del detalle de la póliza. */

import { useState } from 'react';
import { ApiError } from '../../../api/client';
import { haceCuanto } from '../../../api/clientes';
import {
  cambiarEstadoSiniestro,
  erroresDe,
  estadosDeSiniestro,
  fechaIso,
  hoyIso,
  listarSiniestros,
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
                <th>Valor reclamado</th>
                <th>Estado</th>
                <th>Último cambio</th>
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
                </tr>
              ))}
            </tbody>
          </table>
        </div>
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
