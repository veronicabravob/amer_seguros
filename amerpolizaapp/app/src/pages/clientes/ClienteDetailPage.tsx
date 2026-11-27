import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ApiError } from '../../api/client';
import {
  ACCION_DE_ESTADO,
  ETIQUETA_CAMPO,
  PREFERENCIAS,
  actividadDelCliente,
  cambiarEstadoCliente,
  cambiarPreferencias,
  claseDeEstado,
  clasesDeTipo,
  haceCuanto,
  iniciales,
  obtenerCliente,
  polizasDelCliente,
  puedeCambiarEstadoCliente,
  puedeEditarClientes,
  textoDeValor,
  type ClienteFicha,
  type Preferencia,
} from '../../api/clientes';
import { useConsulta } from '../../api/useConsulta';
import { useSesion } from '../../context/useSesion';
import { fechaCorta } from '../../data/fechas';
import { fmt } from '../../data/helpers';
import Modal from '../../components/ui/Modal';
import StatusBadge from '../../components/ui/StatusBadge';
import Switch from '../../components/ui/Switch';
import { usePuede } from '../../components/auth/permisos';

/** Ficha del cliente (HU-010): datos, pólizas, preferencias y actividad en una sola pantalla. */
export default function ClienteDetailPage() {
  const navigate = useNavigate();
  const { id: idTexto } = useParams<{ id: string }>();
  const id = idTexto !== undefined && /^\d+$/.test(idTexto) ? Number(idTexto) : null;
  const { usuario } = useSesion();
  const puedeEditar = puedeEditarClientes(usuario?.rol);
  const puedeCambiarEstado = puedeCambiarEstadoCliente(usuario?.rol);
  const puede = usePuede();

  const ficha = useConsulta((signal) => obtenerCliente(id ?? 0, signal), [id], { activa: id !== null });
  const polizas = useConsulta((signal) => polizasDelCliente(id ?? 0, signal), [id], {
    activa: id !== null,
  });
  const actividad = useConsulta((signal) => actividadDelCliente(id ?? 0, signal), [id], {
    activa: id !== null,
  });

  // Copia local para que el interruptor responda al instante y se confirme con el API.
  const [cliente, setCliente] = useState<ClienteFicha | null>(null);
  const [errorPreferencia, setErrorPreferencia] = useState<string | null>(null);
  const [confirmarEstado, setConfirmarEstado] = useState(false);
  const [errorEstado, setErrorEstado] = useState<string | null>(null);
  const [cambiandoEstado, setCambiandoEstado] = useState(false);
  useEffect(() => setCliente(ficha.datos), [ficha.datos]);

  const noExiste = id === null || (ficha.error instanceof ApiError && ficha.error.estado === 404);
  if (noExiste) {
    return (
      <div className="card empty" data-testid="cliente-no-encontrado">
        <div style={{ fontSize: 15, fontWeight: 700, color: 'var(--ink)' }}>Cliente no encontrado</div>
        <div style={{ marginTop: 6 }}>El cliente que buscas no existe o ya no está disponible.</div>
        <div style={{ marginTop: 14 }}>
          <Link to="/clientes" className="btn btn-sm" data-testid="link-volver-clientes">
            Ir al listado de clientes
          </Link>
        </div>
      </div>
    );
  }
  if (ficha.error !== null) {
    return (
      <div className="card empty" data-testid="cliente-error">
        {ficha.error.message}
        <div style={{ marginTop: 12 }}>
          <button className="btn btn-sm" type="button" onClick={ficha.recargar}>
            Reintentar
          </button>
        </div>
      </div>
    );
  }
  if (cliente === null) return <div className="card empty">Cargando cliente…</div>;

  const tipo = clasesDeTipo(cliente.tipo);
  const documento = `${cliente.tipo_documento} ${cliente.documento}`.trim();
  const listaPolizas = polizas.datos ?? [];

  const alternar = async (campo: Preferencia | 'autoriza_datos') => {
    if (!puedeEditar) return;
    const anterior = cliente;
    setErrorPreferencia(null);
    setCliente({ ...cliente, [campo]: !cliente[campo] });
    try {
      setCliente(await cambiarPreferencias(cliente.id, { [campo]: !anterior[campo] }));
      actividad.recargar();
    } catch (fallo) {
      setCliente(anterior);
      setErrorPreferencia(fallo instanceof Error ? fallo.message : 'No se pudo guardar la preferencia');
    }
  };

  const siguiente = ACCION_DE_ESTADO[cliente.estado];

  // HU-011: ciclo de estado (RN-1) con confirmación; un 409 se muestra en el modal (CA-4).
  const cambiarEstado = async () => {
    setErrorEstado(null);
    setCambiandoEstado(true);
    try {
      setCliente(await cambiarEstadoCliente(cliente.id, siguiente.destino));
      setConfirmarEstado(false);
      actividad.recargar();
    } catch (fallo) {
      setErrorEstado(fallo instanceof Error ? fallo.message : 'No se pudo cambiar el estado');
    } finally {
      setCambiandoEstado(false);
    }
  };

  return (
    <div data-testid="cliente-ficha">
      <div className="det-back" onClick={() => navigate('/clientes')}>
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        Volver a clientes
      </div>

      <div className="det-hd">
        <div style={{ minWidth: 0 }}>
          <div className="det-title">
            <div className={`cav cav-lg ${tipo.avatar}`}>{iniciales(cliente.nombre)}</div>
            <span data-testid="ficha-nombre">{cliente.nombre}</span>
            <span data-testid="ficha-estado">
              <StatusBadge label={cliente.estado} cls={claseDeEstado(cliente.estado)} />
            </span>
            <span className={`tp ${tipo.etiqueta}`} data-testid="ficha-tipo">
              {tipo.texto}
            </span>
          </div>
          <div className="det-quick">
            <span className="qi" data-testid="ficha-documento">
              {documento}
            </span>
            <span className="qi" data-testid="ficha-telefono">
              {cliente.telefono || '—'}
            </span>
            <span className="qi" data-testid="ficha-correo">
              {cliente.correo || '—'}
            </span>
            <span className="qi" data-testid="ficha-ciudad">
              {cliente.ciudad || '—'}
            </span>
          </div>
        </div>
        <div className="det-actions">
          {puedeEditar && (
            <Link to={`/clientes/${cliente.id}/editar`} className="btn" data-testid="btn-editar-cliente">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
                <path d="M18.5 2.5a2.12 2.12 0 0 1 3 3L12 15l-4 1 1-4z" />
              </svg>
              Editar
            </Link>
          )}
          {puedeCambiarEstado && (
            <button
              className="btn"
              type="button"
              onClick={() => {
                setErrorEstado(null);
                setConfirmarEstado(true);
              }}
              data-testid="btn-cambiar-estado"
            >
              {siguiente.accion}
            </button>
          )}
          {puede('polizas.crear') && (
            <Link to={`/polizas/nueva?cliente=${cliente.id}`} className="btn btn-pri" data-testid="btn-crear-poliza">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
                <path d="M12 5v14M5 12h14" />
              </svg>
              Nueva póliza
            </Link>
          )}
        </div>
      </div>

      <div className="det-grid">
        <div className="card">
          <div className="sc-hd">Datos del cliente</div>
          <div className="info-grid">
            <InfoItem label="Documento" value={documento} mono />
            <InfoItem label="Tipo de cliente" value={cliente.tipo} />
            <InfoItem label="Teléfono" value={cliente.telefono} />
            <InfoItem label="Correo" value={cliente.correo} />
            <InfoItem label="Ciudad" value={[cliente.ciudad, cliente.departamento].filter(Boolean).join(', ')} />
            <InfoItem label="Dirección" value={cliente.direccion} />
            <InfoItem label="Categoría" value={cliente.categoria} />
            <InfoItem label="Referido por" value={cliente.referido_por} />
            <InfoItem label="Cliente desde" value={fechaCorta(cliente.creado_en)} />
          </div>
        </div>
        <div className="card side-card">
          <div className="prima-big">
            <div className="prima-num" data-testid="ficha-polizas">
              {cliente.polizas}
            </div>
            <div className="prima-lbl">{cliente.polizas === 1 ? 'póliza asociada' : 'pólizas asociadas'}</div>
          </div>
          <div className="kv">
            <span className="k">Estado</span>
            <span className="v">{cliente.estado}</span>
          </div>
          <div className="kv">
            <span className="k">Autoriza datos</span>
            <span className="v" data-testid="ficha-autoriza">
              {cliente.autoriza_datos ? 'Sí' : 'No'}
            </span>
          </div>
          {cliente.autoriza_datos && cliente.autoriza_datos_en && (
            <div className="kv">
              <span className="k">Registrada</span>
              <span className="v">
                {fechaCorta(cliente.autoriza_datos_en)}
                {cliente.autoriza_datos_por ? ` · ${cliente.autoriza_datos_por}` : ''}
              </span>
            </div>
          )}
        </div>
      </div>

      <div className="card" style={{ marginTop: 18 }} data-testid="bloque-polizas">
        <div className="sc-hd">Pólizas del cliente</div>
        {polizas.error !== null ? (
          <div className="empty">{polizas.error.message}</div>
        ) : polizas.datos === null ? (
          <div className="empty">Cargando pólizas…</div>
        ) : listaPolizas.length === 0 ? (
          <div className="empty" data-testid="polizas-vacio">
            Este cliente aún no tiene pólizas
            {puedeEditar && (
              <div style={{ marginTop: 12 }}>
                <Link
                  to={`/polizas/nueva?cliente=${cliente.id}`}
                  className="btn btn-sm btn-pri"
                  data-testid="btn-crear-poliza"
                >
                  Crear póliza
                </Link>
              </div>
            )}
          </div>
        ) : (
          <table className="tbl">
            <thead>
              <tr>
                <th>Nº de póliza</th>
                <th>Ramo</th>
                <th>Aseguradora</th>
                <th>Prima</th>
                <th>Estado</th>
              </tr>
            </thead>
            <tbody>
              {listaPolizas.map((p) => (
                <tr
                  className="prow"
                  key={p.id}
                  onClick={() => navigate(`/polizas/${p.id}`)}
                  data-testid="poliza-fila"
                >
                  <td>
                    <span className="pnum mono">{p.numero}</span>
                  </td>
                  <td>{p.ramo}</td>
                  <td>{p.aseguradora}</td>
                  <td className="money">{fmt(Number(p.prima))}</td>
                  <td>
                    <StatusBadge label={p.estado} cls={p.estado === 'Vigente' ? 'st-vigente' : 'st-off'} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="det-grid" style={{ marginTop: 18 }}>
        <div className="card" data-testid="actividad">
          <div className="sc-hd">Actividad reciente</div>
          <div className="timeline" style={{ padding: '10px 20px 18px' }}>
            {(actividad.datos ?? []).length === 0 ? (
              <div className="empty">Sin actividad registrada</div>
            ) : (
              (actividad.datos ?? []).map((e) => (
                <div className="tl-item" key={e.id} data-testid="actividad-item">
                  <div className="tl-dot" />
                  <div>
                    <div className="tl-t">{e.resumen}</div>
                    {e.cambios.length > 0 && (
                      <div className="tl-d">
                        {e.cambios
                          .map(
                            (c) =>
                              `${ETIQUETA_CAMPO[c.campo] ?? c.campo}: ${textoDeValor(c.antes)} → ${textoDeValor(c.despues)}`,
                          )
                          .join(' · ')}
                      </div>
                    )}
                    <div className="tl-d">
                      {haceCuanto(e.fecha)}
                      {e.usuario ? ` · ${e.usuario}` : ''}
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="card side-card">
          <div className="sc-hd">Notificaciones al cliente</div>
          {errorPreferencia !== null && (
            <div className="login-err" role="alert" style={{ margin: 12 }}>
              {errorPreferencia}
            </div>
          )}
          {!cliente.autoriza_datos && (
            <div className="hint" style={{ padding: '10px 18px 0' }} data-testid="notif-sin-autorizacion">
              Sin autorización de datos no se enviarán correos automáticos.
            </div>
          )}
          {PREFERENCIAS.map((p) => (
            <div className="notif-row" key={p.campo}>
              <span>{p.etiqueta}</span>
              <Switch
                small
                on={cliente[p.campo]}
                onToggle={() => alternar(p.campo)}
                label={p.etiqueta}
                testId={`notif-${p.campo}`}
              />
            </div>
          ))}
          <div className="notif-row">
            <span>Autoriza tratamiento de datos</span>
            <Switch
              small
              on={cliente.autoriza_datos}
              onToggle={() => alternar('autoriza_datos')}
              label="Autoriza tratamiento de datos"
              testId="notif-autoriza_datos"
            />
          </div>
        </div>
      </div>

      {confirmarEstado && (
        <ConfirmarEstado
          actual={cliente.estado}
          destino={siguiente.destino}
          accion={siguiente.accion}
          error={errorEstado}
          enviando={cambiandoEstado}
          onConfirmar={cambiarEstado}
          onCerrar={() => setConfirmarEstado(false)}
        />
      )}
    </div>
  );
}

function ConfirmarEstado({
  actual,
  destino,
  accion,
  error,
  enviando,
  onConfirmar,
  onCerrar,
}: {
  actual: string;
  destino: string;
  accion: string;
  error: string | null;
  enviando: boolean;
  onConfirmar: () => void;
  onCerrar: () => void;
}) {
  return (
    <Modal title={accion} onClose={onCerrar}>
      <div data-testid="modal-estado">
        {error !== null && (
          <div className="login-err" role="alert" data-testid="estado-error">
            {error}
          </div>
        )}
        <p style={{ fontSize: 13.5, color: 'var(--ink2)' }}>
          El cliente pasará de <b>{actual}</b> a <b>{destino}</b>.
          {destino === 'Inactivo' && ' Dejará de aparecer al crear pólizas, pero se conserva en el histórico.'}
        </p>
        <div style={{ display: 'flex', gap: 10, marginTop: 16 }}>
          <button className="btn" style={{ flex: 1 }} type="button" onClick={onCerrar}>
            Cancelar
          </button>
          <button
            className="btn btn-pri"
            style={{ flex: 1, justifyContent: 'center' }}
            type="button"
            onClick={onConfirmar}
            disabled={enviando}
            data-testid="btn-confirmar-estado"
          >
            {accion}
          </button>
        </div>
      </div>
    </Modal>
  );
}

function InfoItem({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="info-item">
      <div className="info-l">{label}</div>
      <div className={`info-v${mono ? ' mono' : ''}`}>{value || '—'}</div>
    </div>
  );
}
