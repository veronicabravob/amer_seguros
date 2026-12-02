/**
 * HU-050 — pestaña «Riesgos» del detalle de una póliza colectiva: los vehículos o personas que la
 * componen, con chips Activos / Retirados / Todos, búsqueda, agregar, retirar, tarjeta de
 * propiedad por placa y descarga en Excel. Agregar o retirar no cambia la prima (CA-9).
 */

import { useEffect, useRef, useState } from 'react';
import { erroresDe, fechaIso, hoyIso, SIN_ERRORES, urlDescarga, validarArchivo, FORMATOS_ARCHIVO, type ErroresFormulario } from '../../../api/expediente';
import {
  agregarRiesgo,
  descargarRiesgos,
  listarRiesgos,
  retirarRiesgo,
  riesgoVacio,
  subirTarjeta,
  type FiltroRiesgos,
  type Riesgo,
  type RiesgoFormulario,
} from '../../../api/riesgos';
import { soloDigitos } from '../../../api/emision';
import { useConsulta } from '../../../api/useConsulta';
import Chips from '../../../components/ui/Chips';
import Modal from '../../../components/ui/Modal';
import { pesos } from '../../../data/helpers';
import { LIMITE_BUSQUEDA, LIMITES } from '../../../data/limites';
import { AvisoError, EncabezadoPestana, ErrorCampo, PieModal } from './comun';

type Props = {
  polizaId: number;
  /** HU-020 / RN-6: agregar, retirar y cargar la tarjeta exigen poder editar la póliza. */
  puedeEditar: boolean;
  /** Sólo las Vigentes admiten movimientos (la tarjeta se carga siempre). */
  vigente: boolean;
  fechaInicio: string;
  fechaFin: string;
  /** Tras un movimiento: recargar el detalle (contador). */
  alCambiar: () => void;
  /** CA-9: abre la pestaña Anexos con su diálogo. */
  onRegistrarAnexo: () => void;
};

const RETARDO_BUSQUEDA_MS = 250;

const miles = (digitos: string) => (digitos === '' ? '' : new Intl.NumberFormat('es-CO').format(Number(digitos)));

export default function RiesgosTab({ polizaId, puedeEditar, vigente, fechaInicio, fechaFin, alCambiar, onRegistrarAnexo }: Props) {
  const [estado, setEstado] = useState<FiltroRiesgos>('activos');
  const [busqueda, setBusqueda] = useState('');
  const [q, setQ] = useState('');
  useEffect(() => {
    const t = window.setTimeout(() => setQ(busqueda), RETARDO_BUSQUEDA_MS);
    return () => window.clearTimeout(t);
  }, [busqueda]);
  const riesgos = useConsulta((signal) => listarRiesgos(polizaId, estado, q, signal), [polizaId, estado, q]);
  const [agregando, setAgregando] = useState(false);
  const [retirando, setRetirando] = useState<Riesgo | null>(null);
  // CA-9: tras agregar o retirar se sugiere registrar un anexo si cambia el valor.
  const [movimiento, setMovimiento] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [descargando, setDescargando] = useState(false);

  const datos = riesgos.datos;
  const conPlaca = datos?.con_placa ?? false;
  const movimientos = puedeEditar && vigente;

  const listo = (mensaje: string) => {
    setMovimiento(mensaje);
    riesgos.recargar();
    alCambiar();
  };

  async function descargar() {
    setError(null);
    setDescargando(true);
    try {
      await descargarRiesgos(polizaId, estado, q);
    } catch (fallo) {
      setError(fallo instanceof Error ? fallo.message : 'No se pudo descargar');
    } finally {
      setDescargando(false);
    }
  }

  const chips = [
    { key: 'activos', label: 'Activos', count: datos?.conteos.activos ?? 0, testId: 'riesgos-chip-activos' },
    { key: 'retirados', label: 'Retirados', count: datos?.conteos.retirados ?? 0, testId: 'riesgos-chip-retirados' },
    { key: 'todos', label: 'Todos', count: datos?.conteos.todos ?? 0, testId: 'riesgos-chip-todos' },
  ];

  return (
    <div className="card" data-testid="riesgos">
      <EncabezadoPestana titulo="Riesgos de la póliza colectiva">
        <button className="btn btn-sm" type="button" onClick={descargar} disabled={descargando} data-testid="btn-descargar-riesgos">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
            <path d="M12 3v12M7 10l5 5 5-5M5 21h14" />
          </svg>
          {descargando ? 'Descargando…' : 'Descargar riesgos'}
        </button>
        {movimientos && (
          <button className="btn btn-pri btn-sm" type="button" onClick={() => setAgregando(true)} data-testid="btn-nuevo-riesgo">
            Agregar riesgo
          </button>
        )}
      </EncabezadoPestana>

      <div style={{ padding: '12px 18px 0' }}>
        {puedeEditar && !vigente && (
          <p className="hint" data-testid="riesgos-no-vigente" style={{ marginTop: 0 }}>
            La póliza no está vigente: no admite agregar ni retirar riesgos.
          </p>
        )}
        {movimiento !== null && (
          <div className="aviso-wn" role="status" data-testid="riesgos-aviso-anexo">
            <span>
              <b>{movimiento}.</b> Si este movimiento cambia el valor de la póliza, registra un anexo.
            </span>
            <div style={{ flex: 1 }} />
            <button className="btn btn-sm" type="button" onClick={onRegistrarAnexo} data-testid="btn-riesgos-registrar-anexo">
              Registrar anexo
            </button>
          </div>
        )}
        {error !== null && <AvisoError mensaje={error} testid="riesgos-error" />}
        <div className="toolbar">
          <div className="tb-search" style={{ maxWidth: 300 }}>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <circle cx="11" cy="11" r="8" />
              <path d="M21 21l-4-4" />
            </svg>
            <input
              placeholder={conPlaca ? 'Buscar placa, nombre o identificación…' : 'Buscar nombre o identificación…'}
              aria-label="Buscar riesgo por placa, nombre o identificación"
              maxLength={LIMITE_BUSQUEDA}
              value={busqueda}
              onChange={(e) => setBusqueda(e.target.value)}
              data-testid="riesgos-buscador"
            />
          </div>
          <Chips label="Estado del riesgo" chips={chips} active={estado} onChange={(k) => setEstado(k as FiltroRiesgos)} />
          <div style={{ flex: 1 }} />
          {datos !== null && (
            <span className="hint" data-testid="riesgos-total-activos">
              Prima de los activos: <b className="money">{pesos(datos.total_prima_activos)}</b>
            </span>
          )}
        </div>
      </div>

      {riesgos.error !== null ? (
        <div className="empty">{riesgos.error.message}</div>
      ) : datos === null ? (
        <div className="empty">Cargando riesgos…</div>
      ) : datos.resultados.length === 0 ? (
        <div className="empty" data-testid="riesgos-vacio">
          {q.trim() !== '' ? 'Ningún riesgo coincide con la búsqueda' : estado === 'retirados' ? 'No hay riesgos retirados' : 'Esta póliza no tiene riesgos'}
        </div>
      ) : (
        <div className="tblwrap">
          <table className="tbl">
            <thead>
              <tr>
                {conPlaca && <th>Placa</th>}
                <th>Asegurado</th>
                <th>Identificación</th>
                <th>Ingreso</th>
                <th>Retiro</th>
                <th>Estado</th>
                <th>Prima neta</th>
                <th>Tarjeta de propiedad</th>
                {movimientos && <th aria-label="Acciones" />}
              </tr>
            </thead>
            <tbody>
              {datos.resultados.map((r) => (
                <tr key={r.id} className="prow" data-testid="riesgo-registro" data-placa={r.placa}>
                  {conPlaca && <td className="mono" data-testid="riesgo-registro-placa">{r.placa}</td>}
                  <td data-testid="riesgo-registro-nombre">{r.nombre_asegurado}</td>
                  <td className="mono">{r.numero_identificacion}</td>
                  <td>{fechaIso(r.fecha_ingreso)}</td>
                  <td data-testid="riesgo-registro-retiro">
                    {r.fecha_retiro ? fechaIso(r.fecha_retiro) : '—'}
                    {r.observacion_retiro && <div className="hint">{r.observacion_retiro}</div>}
                  </td>
                  <td>
                    <span className={`badge ${r.estado === 'Activo' ? 'st-vigente' : 'st-off'}`} data-testid="riesgo-registro-estado">
                      <span className="b-dot" />
                      {r.estado}
                    </span>
                  </td>
                  <td className="money">{pesos(r.prima_neta)}</td>
                  <td>
                    <Tarjeta
                      riesgo={r}
                      puedeEditar={puedeEditar}
                      alCargar={() => {
                        riesgos.recargar();
                        alCambiar();
                      }}
                    />
                  </td>
                  {movimientos && (
                    <td>
                      {r.estado === 'Activo' && (
                        <button className="btn btn-sm" type="button" onClick={() => setRetirando(r)} data-testid="btn-retirar-riesgo">
                          Retirar
                        </button>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {agregando && (
        <ModalAgregar
          polizaId={polizaId}
          conPlaca={conPlaca}
          fechaInicio={fechaInicio}
          fechaFin={fechaFin}
          onCerrar={() => setAgregando(false)}
          onListo={(r) => {
            setAgregando(false);
            listo(`Se agregó el riesgo ${r.placa || r.nombre_asegurado}`);
          }}
        />
      )}
      {retirando !== null && (
        <ModalRetirar
          riesgo={retirando}
          fechaInicio={fechaInicio}
          fechaFin={fechaFin}
          onCerrar={() => setRetirando(null)}
          onListo={(r) => {
            setRetirando(null);
            listo(`Se retiró el riesgo ${r.placa || r.nombre_asegurado}`);
          }}
        />
      )}
    </div>
  );
}

/** CA-10: la tarjeta de propiedad del riesgo (descargar) o el botón para cargarla. */
function Tarjeta({ riesgo, puedeEditar, alCargar }: { riesgo: Riesgo; puedeEditar: boolean; alCargar: () => void }) {
  const entrada = useRef<HTMLInputElement>(null);
  const [subiendo, setSubiendo] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function elegir(archivo: File | undefined) {
    if (!archivo) return;
    const aviso = validarArchivo(archivo);
    if (aviso !== null) {
      setError(aviso);
      return;
    }
    setError(null);
    setSubiendo(true);
    try {
      await subirTarjeta(riesgo.id, archivo);
      alCargar();
    } catch (fallo) {
      setError(fallo instanceof Error ? fallo.message : 'No se pudo cargar la tarjeta');
    } finally {
      setSubiendo(false);
      if (entrada.current) entrada.current.value = '';
    }
  }

  return (
    <div data-testid="riesgo-tarjeta">
      {riesgo.tarjeta !== null ? (
        <a href={urlDescarga(riesgo.tarjeta.id)} download={riesgo.tarjeta.nombre} data-testid="riesgo-tarjeta-descargar">
          {riesgo.tarjeta.nombre}
        </a>
      ) : (
        <span className="hint" data-testid="riesgo-tarjeta-sin">Sin tarjeta</span>
      )}
      {puedeEditar && (
        <div style={{ marginTop: 4 }}>
          <input
            ref={entrada}
            type="file"
            accept={FORMATOS_ARCHIVO.accept}
            hidden
            onChange={(e) => elegir(e.target.files?.[0])}
            aria-label={`Tarjeta de propiedad de ${riesgo.placa || riesgo.nombre_asegurado}`}
            data-testid="riesgo-tarjeta-archivo"
          />
          <button className="btn btn-sm" type="button" disabled={subiendo} onClick={() => entrada.current?.click()} data-testid="btn-cargar-tarjeta">
            {subiendo ? 'Cargando…' : riesgo.tarjeta !== null ? 'Reemplazar' : 'Cargar tarjeta'}
          </button>
        </div>
      )}
      {error !== null && <span className="hint err" role="alert" style={{ display: 'block' }} data-testid="riesgo-tarjeta-error">{error}</span>}
    </div>
  );
}

function ModalAgregar({
  polizaId,
  conPlaca,
  fechaInicio,
  fechaFin,
  onCerrar,
  onListo,
}: {
  polizaId: number;
  conPlaca: boolean;
  fechaInicio: string;
  fechaFin: string;
  onCerrar: () => void;
  onListo: (r: Riesgo) => void;
}) {
  const hoy = hoyIso();
  const porOmision = hoy < fechaInicio ? fechaInicio : hoy > fechaFin ? fechaFin : hoy;
  const [entrada, setEntrada] = useState<RiesgoFormulario>(() => riesgoVacio(porOmision));
  const [errores, setErrores] = useState<ErroresFormulario>(SIN_ERRORES);
  const [guardando, setGuardando] = useState(false);
  const cambiar = (parcial: Partial<RiesgoFormulario>) => setEntrada((e) => ({ ...e, ...parcial }));

  async function guardar() {
    setGuardando(true);
    setErrores(SIN_ERRORES);
    try {
      onListo(await agregarRiesgo(polizaId, entrada, conPlaca));
    } catch (fallo) {
      setErrores(erroresDe(fallo));
    } finally {
      setGuardando(false);
    }
  }

  const e = errores.campos;
  const atributos = (campo: string) => ({
    'aria-invalid': e[campo] !== undefined,
    'aria-describedby': e[campo] !== undefined ? `nuevo-riesgo-${campo}-error` : undefined,
  });
  return (
    <Modal title="Agregar riesgo" onClose={onCerrar}>
      {errores.general !== null && <AvisoError mensaje={errores.general} testid="nuevo-riesgo-error" />}
      <div className="fgrid">
        <div className="field">
          <label className="lbl" htmlFor="nuevo-riesgo-fecha_ingreso">Fecha de ingreso <span className="req">*</span></label>
          <input
            id="nuevo-riesgo-fecha_ingreso"
            className="inp"
            type="date"
            min={fechaInicio}
            max={fechaFin}
            value={entrada.fecha_ingreso}
            onChange={(ev) => cambiar({ fecha_ingreso: ev.target.value })}
            {...atributos('fecha_ingreso')}
            data-testid="nuevo-riesgo-fecha_ingreso"
          />
          <ErrorCampo id="nuevo-riesgo-fecha_ingreso" mensaje={e.fecha_ingreso} />
        </div>
        {conPlaca && (
          <div className="field">
            <label className="lbl" htmlFor="nuevo-riesgo-placa">Placa <span className="req">*</span></label>
            <input
              id="nuevo-riesgo-placa"
              className="inp mono"
              style={{ textTransform: 'uppercase' }}
              placeholder="ABC123"
              maxLength={LIMITES.riesgo.placa}
              value={entrada.placa}
              onChange={(ev) => cambiar({ placa: ev.target.value })}
              {...atributos('placa')}
              data-testid="nuevo-riesgo-placa"
            />
            <ErrorCampo id="nuevo-riesgo-placa" mensaje={e.placa} />
          </div>
        )}
        <div className="field">
          <label className="lbl" htmlFor="nuevo-riesgo-nombre_asegurado">Nombre del asegurado <span className="req">*</span></label>
          <input
            id="nuevo-riesgo-nombre_asegurado"
            className="inp"
            maxLength={LIMITES.riesgo.nombre_asegurado}
            value={entrada.nombre_asegurado}
            onChange={(ev) => cambiar({ nombre_asegurado: ev.target.value })}
            {...atributos('nombre_asegurado')}
            data-testid="nuevo-riesgo-nombre_asegurado"
          />
          <ErrorCampo id="nuevo-riesgo-nombre_asegurado" mensaje={e.nombre_asegurado} />
        </div>
        <div className="field">
          <label className="lbl" htmlFor="nuevo-riesgo-numero_identificacion">Número de identificación <span className="req">*</span></label>
          <input
            id="nuevo-riesgo-numero_identificacion"
            className="inp mono"
            maxLength={LIMITES.riesgo.numero_identificacion}
            value={entrada.numero_identificacion}
            onChange={(ev) => cambiar({ numero_identificacion: ev.target.value })}
            {...atributos('numero_identificacion')}
            data-testid="nuevo-riesgo-numero_identificacion"
          />
          <ErrorCampo id="nuevo-riesgo-numero_identificacion" mensaje={e.numero_identificacion} />
        </div>
        <div className="field">
          <label className="lbl" htmlFor="nuevo-riesgo-prima_neta">Prima neta <span className="req">*</span></label>
          <input
            id="nuevo-riesgo-prima_neta"
            className="inp money"
            inputMode="numeric"
            placeholder="$ 0"
            value={miles(entrada.prima_neta)}
            onChange={(ev) => cambiar({ prima_neta: soloDigitos(ev.target.value) })}
            {...atributos('prima_neta')}
            data-testid="nuevo-riesgo-prima_neta"
          />
          <ErrorCampo id="nuevo-riesgo-prima_neta" mensaje={e.prima_neta} />
        </div>
      </div>
      <p className="hint" style={{ marginTop: 10 }}>
        Agregar el riesgo no cambia la prima de la póliza: si cambia su valor, registra un anexo.
      </p>
      <PieModal onCancelar={onCerrar} onGuardar={guardar} guardando={guardando} texto="Agregar riesgo" testId="btn-guardar-riesgo" />
    </Modal>
  );
}

function ModalRetirar({
  riesgo,
  fechaInicio,
  fechaFin,
  onCerrar,
  onListo,
}: {
  riesgo: Riesgo;
  fechaInicio: string;
  fechaFin: string;
  onCerrar: () => void;
  onListo: (r: Riesgo) => void;
}) {
  const hoy = hoyIso();
  const minimo = riesgo.fecha_ingreso > fechaInicio ? riesgo.fecha_ingreso : fechaInicio;
  const porOmision = hoy < minimo ? minimo : hoy > fechaFin ? fechaFin : hoy;
  const [fecha, setFecha] = useState(porOmision);
  const [observacion, setObservacion] = useState('');
  const [errores, setErrores] = useState<ErroresFormulario>(SIN_ERRORES);
  const [guardando, setGuardando] = useState(false);

  async function guardar() {
    setGuardando(true);
    setErrores(SIN_ERRORES);
    try {
      onListo(await retirarRiesgo(riesgo.id, { fecha_retiro: fecha, observacion }));
    } catch (fallo) {
      setErrores(erroresDe(fallo));
    } finally {
      setGuardando(false);
    }
  }

  const e = errores.campos;
  return (
    <Modal title={`Retirar ${riesgo.placa ? `la placa ${riesgo.placa}` : riesgo.nombre_asegurado}`} onClose={onCerrar}>
      {errores.general !== null && <AvisoError mensaje={errores.general} testid="retirar-riesgo-error" />}
      <p style={{ fontSize: 13.5, color: 'var(--ink2)', marginTop: 0 }}>
        {riesgo.nombre_asegurado} · {riesgo.numero_identificacion} · ingresó el {fechaIso(riesgo.fecha_ingreso)}
      </p>
      <div className="fgrid">
        <div className="field">
          <label className="lbl" htmlFor="retirar-riesgo-fecha">Fecha de retiro <span className="req">*</span></label>
          <input
            id="retirar-riesgo-fecha"
            className="inp"
            type="date"
            min={minimo}
            max={fechaFin}
            value={fecha}
            onChange={(ev) => setFecha(ev.target.value)}
            aria-invalid={e.fecha_retiro !== undefined}
            aria-describedby={e.fecha_retiro !== undefined ? 'retirar-riesgo-fecha-error' : undefined}
            data-testid="retirar-riesgo-fecha"
          />
          <ErrorCampo id="retirar-riesgo-fecha" mensaje={e.fecha_retiro} />
        </div>
        <div className="field full">
          <label className="lbl" htmlFor="retirar-riesgo-observacion">Observación</label>
          <textarea
            id="retirar-riesgo-observacion"
            className="inp"
            rows={3}
            maxLength={LIMITES.retiroRiesgo.observacion}
            placeholder="Por qué se retira (opcional)"
            value={observacion}
            onChange={(ev) => setObservacion(ev.target.value)}
            aria-invalid={e.observacion !== undefined}
            aria-describedby={e.observacion !== undefined ? 'retirar-riesgo-observacion-error' : undefined}
            data-testid="retirar-riesgo-observacion"
          />
          <ErrorCampo id="retirar-riesgo-observacion" mensaje={e.observacion} />
        </div>
      </div>
      <PieModal onCancelar={onCerrar} onGuardar={guardar} guardando={guardando} texto="Retirar riesgo" testId="btn-confirmar-retiro" />
    </Modal>
  );
}
