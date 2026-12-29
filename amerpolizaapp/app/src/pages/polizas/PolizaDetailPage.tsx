import { useState } from 'react';
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { haceCuanto } from '../../api/clientes';
import { listaLegible } from '../../api/documentos';
import { pesosConSigno } from '../../api/expediente';
import {
  actividadDePoliza,
  claseDeVigencia,
  colorDeVigencia,
  fechaDeDia,
  obtenerPoliza,
  porcentaje,
  totalRetenciones,
  type PolizaDetalle,
} from '../../api/polizas';
import { useConsulta } from '../../api/useConsulta';
import { usePuede } from '../../components/auth/permisos';
import CancelarPolizaDialogo from './CancelarPolizaDialogo';
import ComisionVendedorCard from './ComisionVendedorCard';
import ObservacionesPoliza from './ObservacionesPoliza';
import ReactivarPolizaDialogo from './ReactivarPolizaDialogo';
import { pesos } from '../../data/helpers';
import Tabs, { type TabDef } from '../../components/ui/Tabs';
import AnexosTab from './expediente/AnexosTab';
import ArchivosTab from './expediente/ArchivosTab';
import CobrosTab from './expediente/CobrosTab';
import HistorialTab from './expediente/HistorialTab';
import RiesgosTab from './expediente/RiesgosTab';
import SiniestrosTab from './expediente/SiniestrosTab';

function pestanas(d: PolizaDetalle, veCobros: boolean): TabDef[] {
  return [
    { key: 'resumen', label: 'Resumen' },
    { key: 'tomador', label: 'Tomador y asegurado' },
    { key: 'anexos', label: 'Anexos', count: String(d.contadores.anexos) },
    { key: 'archivos', label: 'Archivos', count: String(d.contadores.archivos) },
    { key: 'cobros', label: 'Cartera y cobro' },
    { key: 'bitacora', label: 'Historial' },
    { key: 'siniestros', label: 'Siniestros', count: String(d.contadores.siniestros) },
    // HU-050: los riesgos (vehículos o personas) sólo en las colectivas; el contador, los activos.
    { key: 'riesgos', label: 'Riesgos', count: String(d.contadores.riesgos ?? 0) },
    { key: 'actividad', label: 'Actividad' },
  ]
    // HU-029 CA-4: la bitácora de cobro sólo para quien tiene `cobros.ver`.
    .filter((t) => t.key !== 'cobros' || veCobros)
    .filter((t) => t.key !== 'riesgos' || d.tipo === 'Colectiva')
    .map((t) => ({ ...t, testId: `tab-${t.key}` }));
}

const dinero = (valor: string) => pesos(valor);

const PESTANAS = ['resumen', 'tomador', 'anexos', 'archivos', 'cobros', 'bitacora', 'siniestros', 'riesgos', 'actividad'];

export default function PolizaDetailPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { id } = useParams<{ id: string }>();
  const polizaId = Number(id);
  const valido = Number.isInteger(polizaId) && polizaId > 0;
  const puede = usePuede();
  // `?tab=cobros` abre una pestaña concreta (p. ej. "Recordar" de la bandeja, HU-029 CA-5).
  const [params] = useSearchParams();
  const [tab, setTab] = useState(() => {
    const pedida = params.get('tab');
    if (pedida === null || !PESTANAS.includes(pedida)) return 'resumen';
    return pedida === 'cobros' && !puede('cobros.ver') ? 'resumen' : pedida;
  });

  // HU-045: diálogo «Cancelar póliza».
  const [cancelando, setCancelando] = useState(false);
  // HU-045 D8: diálogo «Reactivar póliza».
  const [reactivando, setReactivando] = useState(false);
  // HU-050 CA-9: «Registrar anexo» desde la pestaña Riesgos abre Anexos con su diálogo.
  const [anexoDesdeRiesgos, setAnexoDesdeRiesgos] = useState(false);
  const { datos: d, error, cargando, recargar } = useConsulta(
    (signal) => obtenerPoliza(polizaId, signal),
    [polizaId],
    { activa: valido },
  );
  const actividad = useConsulta((signal) => actividadDePoliza(polizaId, signal), [polizaId], {
    activa: valido && tab === 'actividad',
  });

  // HU-013 CA-6: vuelve al listado con los filtros que tenía (HU-012 D7).
  const desde = (location.state as { desde?: string } | null)?.desde ?? '';
  const volver = () => navigate(`/polizas${desde}`);

  if (!valido || error?.estado === 404) {
    return (
      <div className="card empty" data-testid="poliza-no-encontrada">
        Póliza no encontrada
        <div style={{ marginTop: 12 }}>
          <Link to="/polizas" className="btn btn-sm" data-testid="link-volver-polizas">
            Volver al listado
          </Link>
        </div>
      </div>
    );
  }
  if (error !== null) {
    return (
      <div className="card empty" data-testid="poliza-error">
        {error.message}
        <div style={{ marginTop: 12 }}>
          <button className="btn btn-sm" type="button" onClick={recargar}>
            Reintentar
          </button>
        </div>
      </div>
    );
  }
  // Al recargar la misma póliza (tras un anexo, un archivo…) se conserva la pantalla.
  if (d === null || (cargando && d.id !== polizaId)) {
    return <div className="card empty">Cargando póliza…</div>;
  }

  const tabs = pestanas(d, puede('cobros.ver'));
  const liq = d.liquidacion;
  const retenciones = totalRetenciones(liq);
  const ben = d.beneficiario;

  return (
    <>
      <div className="det-back" onClick={volver} data-testid="btn-volver-polizas" role="link">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        Volver al listado
      </div>

      <div className="det-hd">
        <div style={{ minWidth: 0 }}>
          <div className="det-title">
            <span className="mono" data-testid="poliza-numero">{d.numero}</span>
            <span className={`badge ${claseDeVigencia(d.estado_vigencia)}`} data-testid="poliza-estado" title="Estado de la póliza">
              <span className="b-dot" />{d.estado_vigencia}
            </span>
            {d.nueva && <span className="tag-new">NUEVA</span>}
            {d.renovacion && <span className="tag-ren">RENOV</span>}
          </div>
          <div className="det-meta">{d.cliente} · {d.ramo} · {d.aseguradora}</div>
          <div className="det-vig">
            <div
              className="det-vig-bar"
              role="progressbar"
              aria-label="Avance de la vigencia"
              aria-valuenow={d.avance}
              aria-valuemin={0}
              aria-valuemax={100}
            >
              <i style={{ width: `${d.avance}%`, background: colorDeVigencia(d.estado_vigencia) }} />
            </div>
            <div className="det-vig-txt">
              <span>{fechaDeDia(d.fecha_inicio)}</span>
              <b data-testid="poliza-dias">{d.etiqueta_dias}</b>
              <span>{fechaDeDia(d.fecha_fin)}</span>
            </div>
          </div>
        </div>
        <div className="det-actions">
          {/* HU-020 CA-2: Editar y Renovar sólo en las pólizas que este usuario puede editar. */}
          {d.puede_editar && (
            <button className="btn" type="button" onClick={() => navigate(`/polizas/${d.id}/editar`)} data-testid="btn-editar-poliza">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
                <path d="M18.5 2.5a2.12 2.12 0 0 1 3 3L12 15l-4 1 1-4z" />
              </svg>
              Editar
            </button>
          )}
          {/* HU-016 CA-4: deshabilitada con el motivo cuando no se puede renovar. */}
          {d.puede_editar && (
            <button
              className="btn"
              type="button"
              data-testid="btn-renovar-poliza"
              disabled={!d.renovar.disponible}
              title={d.renovar.disponible ? undefined : d.renovar.motivo}
              aria-describedby={d.renovar.disponible ? undefined : 'poliza-no-renovable'}
              onClick={() => navigate(`/polizas/${d.id}/renovar`)}
            >
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M21 2v6h-6M3 12a9 9 0 0 1 15-6.7L21 8" />
              </svg>
              Renovar
            </button>
          )}
          {/* HU-045: sólo con `polizas.cancelar` y en una póliza en vigor. */}
          {d.puede_cancelar && d.cancelar?.disponible && (
            <button className="btn" type="button" data-testid="btn-cancelar-poliza" onClick={() => setCancelando(true)}>
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <circle cx="12" cy="12" r="9" />
                <path d="M5.6 5.6l12.8 12.8" />
              </svg>
              Cancelar póliza
            </button>
          )}
          {/* HU-045 D8: mismo permiso que cancelar, sólo en una cancelada. */}
          {d.puede_cancelar && d.reactivar?.disponible && (
            <button className="btn" type="button" data-testid="btn-reactivar-poliza" onClick={() => setReactivando(true)}>
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5" />
              </svg>
              Reactivar póliza
            </button>
          )}
          <button className="btn btn-pri" type="button" data-testid="btn-descargar-poliza">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M12 12v9M8 17l4 4 4-4M20 16.7A5 5 0 0 0 18 7h-1.3A8 8 0 1 0 4 15" />
            </svg>
            Descargar
          </button>
        </div>
      </div>

      {/* HU-045: la póliza cancelada dice cuándo, por qué y quién. */}
      {d.cancelacion && (
        <div className="aviso-wn" role="status" data-testid="poliza-cancelada">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
            <circle cx="12" cy="12" r="9" />
            <path d="M5.6 5.6l12.8 12.8" />
          </svg>
          {d.cancelacion.importada ? (
            <span data-testid="poliza-cancelada-detalle">
              <b>Póliza cancelada</b> en el sistema anterior (sin fecha ni motivo registrados).
            </span>
          ) : (
            <span data-testid="poliza-cancelada-detalle">
              <b>Póliza cancelada</b>
              {d.cancelacion.fecha ? <> el <span data-testid="poliza-cancelada-fecha">{fechaDeDia(d.cancelacion.fecha)}</span></> : null}
              {d.cancelacion.motivo ? <> · Motivo: <span data-testid="poliza-cancelada-motivo">{d.cancelacion.motivo}</span></> : null}
              {d.cancelacion.usuario ? <> · Por <span data-testid="poliza-cancelada-usuario">{d.cancelacion.usuario}</span></> : null}
              {d.cancelacion.valor_devolucion !== null && (
                <> · Devolución: <span data-testid="poliza-cancelada-devolucion">{pesos(d.cancelacion.valor_devolucion)}</span></>
              )}
              {d.cancelacion.ajuste_comision !== null && d.cancelacion.ajuste_comision !== undefined && (
                <> · Ajuste de comisión: <span data-testid="poliza-cancelada-ajuste">{pesos(d.cancelacion.ajuste_comision)}</span></>
              )}
              {d.cancelacion.observacion && (
                <span style={{ display: 'block', fontWeight: 500, marginTop: 2 }} data-testid="poliza-cancelada-observacion">
                  {d.cancelacion.observacion}
                </span>
              )}
            </span>
          )}
        </div>
      )}

      {d.puede_editar && !d.renovar.disponible && (
        <p className="hint" id="poliza-no-renovable" data-testid="poliza-no-renovable" style={{ margin: '-6px 0 12px' }}>
          No se puede renovar: {d.renovar.motivo}
        </p>
      )}

      {/* HU-032 D6: no bloquea la póliza; sólo avisa qué falta para completar el expediente. */}
      {d.documentos.pendientes.length > 0 && (
        <div className="aviso-wn" role="status" data-testid="poliza-documentos-pendientes">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
            <path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z" />
            <path d="M14 3v6h6M12 12v4M12 18.5v.5" />
          </svg>
          <span>
            <b>Documentos pendientes:</b>{' '}
            <span data-testid="poliza-documentos-pendientes-lista">{listaLegible(d.documentos.pendientes)}</span>
          </span>
          <div style={{ flex: 1 }} />
          {tab !== 'archivos' && (
            <button
              className="btn btn-sm"
              type="button"
              onClick={() => setTab('archivos')}
              data-testid="btn-ir-archivos"
            >
              {d.puede_editar ? 'Cargar en Archivos' : 'Ver archivos'}
            </button>
          )}
        </div>
      )}

      <Tabs
        tabs={tabs}
        active={tab}
        onChange={(t) => {
          setAnexoDesdeRiesgos(false);
          setTab(t);
        }}
      />

      {tab === 'resumen' && (
        <div className="det-grid">
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16, minWidth: 0 }}>
          <div className="card">
            <div className="sc-hd">Detalles de la póliza</div>
            <div className="info-grid">
              <InfoItem campo="cliente" label="Cliente" value={d.cliente} />
              <InfoItem campo="documento" label="Documento" value={d.documento} mono />
              <InfoItem campo="tipo" label="Tipo" value={d.tipo} />
              <InfoItem campo="aseguradora" label="Aseguradora" value={d.aseguradora} />
              <InfoItem campo="ramo" label="Ramo" value={d.ramo} />
              <InfoItem campo="riesgo" label="Riesgo" value={d.riesgo || '—'} />
              <InfoItem
                campo="expedicion"
                label="Fecha de expedición"
                value={d.fecha_expedicion ? fechaDeDia(d.fecha_expedicion) : '—'}
              />
              <InfoItem campo="inicio" label="Fecha inicio" value={fechaDeDia(d.fecha_inicio)} />
              <InfoItem campo="fin" label="Fecha fin" value={fechaDeDia(d.fecha_fin)} />
              <InfoItem campo="renovable" label="Es renovable" value={d.renovable ? 'Sí' : 'No'} />
              <InfoItem campo="forma-pago" label="Forma de pago" value={d.forma_pago} />
              <InfoItem campo="periodicidad" label="Periodicidad del pago" value={d.periodicidad ?? '—'} />
              <InfoItem campo="asesor" label="Asesor" value={d.asesor ?? 'Sin asignar'} />
              {/* HU-016 RN-2: cadena de renovaciones. */}
              {d.poliza_origen !== null && (
                <EnlacePoliza campo="origen" label="Renovación de" poliza={d.poliza_origen} />
              )}
              {d.renovaciones.map((r) => (
                <EnlacePoliza key={r.id} campo="renovada-por" label="Renovada por" poliza={r} />
              ))}
            </div>
          </div>
          {/* HU-044 D4: notas libres, editables por quien puede editar la póliza. */}
          <ObservacionesPoliza
            key={d.observaciones}
            polizaId={d.id}
            observaciones={d.observaciones ?? ''}
            puedeEditar={d.puede_editar}
            alCambiar={recargar}
          />
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16, minWidth: 0 }}>
          <div className="card side-card" data-testid="poliza-valores">
            <div className="prima-big">
              <div className="prima-num money" data-testid="poliza-prima-anual">{dinero(liq.prima_total)}</div>
              <div className="prima-lbl">Prima anual · IVA incluido</div>
            </div>
            {/* HU-054 CA-7: con anexos con prima, la prima neta se abre en inicial, anexos y total. */}
            {d.anexos_valores ? (
              <>
                <div className="kv" data-testid="poliza-prima-inicial">
                  <span className="k">Prima inicial</span>
                  <span className="v money">{dinero(d.anexos_valores.prima_neta_inicial)}</span>
                </div>
                <div className="kv" data-testid="poliza-prima-anexos">
                  <span className="k">Anexos (+/−)</span>
                  <span className="v money">{pesosConSigno(d.anexos_valores.prima_neta_anexos)}</span>
                </div>
                <div className="kv" data-testid="poliza-prima-neta">
                  <span className="k">Prima total</span><span className="v money">{dinero(liq.prima_neta)}</span>
                </div>
              </>
            ) : (
              <div className="kv" data-testid="poliza-prima-neta">
                <span className="k">Prima neta</span><span className="v money">{dinero(liq.prima_neta)}</span>
              </div>
            )}
            <div className="kv" data-testid="poliza-gastos">
              <span className="k">Gastos</span><span className="v money">{dinero(liq.gastos_expedicion)}</span>
            </div>
            <div className="kv" data-testid="poliza-iva">
              <span className="k">IVA ({porcentaje(liq.pct_iva)})</span>
              <span className="v money">{dinero(liq.valor_iva)}</span>
            </div>
            {/* HU-020 RN-2: sin `comisiones.ver` el API la entrega en null y la fila se quita. */}
            {liq.valor_comision !== null && liq.pct_comision !== null && (
              <div className="kv" data-testid="poliza-comision">
                <span className="k">Comisión ({porcentaje(liq.pct_comision)})</span>
                <span className="v money">{dinero(liq.valor_comision)}</span>
              </div>
            )}
            {/* HU-015 CA-5: retenciones de la aseguradora y comisión neta, también sólo con permiso. */}
            {retenciones !== null && liq.comision_neta !== null && (
              <>
                <div className="kv" data-testid="poliza-retenciones">
                  <span className="k">Retenciones</span>
                  <span className="v money">{dinero(String(retenciones))}</span>
                </div>
                <div className="kv" data-testid="poliza-comision-neta">
                  <span className="k">Comisión neta</span>
                  <span className="v money">{dinero(liq.comision_neta)}</span>
                </div>
              </>
            )}
            <div className="kv" data-testid="poliza-valor-asegurado">
              <span className="k">Valor asegurado</span>
              <span className="v money">{dinero(liq.valor_asegurado)}</span>
            </div>
            <div className="kv" data-testid="poliza-total">
              <span className="k" style={{ fontWeight: 700, color: 'var(--ink)' }}>Total a pagar</span>
              <span className="v money" style={{ color: 'var(--ink)' }}>{dinero(liq.total_pagar)}</span>
            </div>
          </div>
          {/* HU-018: comisión del vendedor, sólo con `comisiones.ver` (HU-020 RN-2). */}
          {puede('comisiones.ver') && <ComisionVendedorCard polizaId={d.id} />}
          </div>
        </div>
      )}

      {tab === 'tomador' && (
        <div className="det-grid">
          <div className="card">
            <div className="sc-hd">Tomador y asegurado</div>
            <div className="info-grid">
              <InfoItem campo="tomador-nombre" label="Nombre del tomador" value={d.tomador.nombre} />
              <InfoItem
                campo="tomador-documento"
                label="Documento del tomador"
                value={`${d.tomador.tipo_documento} ${d.tomador.documento}`}
                mono
              />
              <InfoItem campo="relacion" label="Relación" value={d.relacion} />
              <InfoItem campo="asegurado-nombre" label="Nombre del asegurado" value={d.asegurado.nombre} />
              <InfoItem
                campo="asegurado-documento"
                label="Documento del asegurado"
                value={`${d.asegurado.tipo_documento} ${d.asegurado.documento}`}
                mono
              />
              <InfoItem campo="tipo-persona" label="Tipo de persona" value={d.asegurado.tipo_persona} />
            </div>
          </div>
          <div className="card side-card" data-testid="beneficiario">
            <div className="sc-hd">Beneficiario oneroso</div>
            {ben.aplica ? (
              <>
                <div className="kv">
                  <span className="k">Nombre</span>
                  <span className="v" data-testid="beneficiario-nombre">{ben.nombre || 'Sin registrar'}</span>
                </div>
                <div className="kv">
                  <span className="k">Documento</span>
                  <span className="v mono" data-testid="beneficiario-documento">{ben.documento || 'Sin registrar'}</span>
                </div>
                <div className="kv">
                  <span className="k">En la remisión</span>
                  <span className="v" data-testid="beneficiario-remision">{ben.en_remision ? 'Sí' : 'No'}</span>
                </div>
              </>
            ) : (
              <div className="empty" data-testid="beneficiario-no-aplica">No aplica</div>
            )}
          </div>
        </div>
      )}

      {tab === 'actividad' && (
        <div className="card" data-testid="actividad">
          <div className="sc-hd">Actividad reciente</div>
          <div className="timeline" style={{ padding: '10px 20px 18px' }}>
            {actividad.error !== null ? (
              <div className="empty">{actividad.error.message}</div>
            ) : actividad.datos === null ? (
              <div className="empty">Cargando actividad…</div>
            ) : actividad.datos.length === 0 ? (
              <div className="empty">Sin actividad registrada</div>
            ) : (
              actividad.datos.map((e) => (
                <div className="tl-item" key={e.id} data-testid="actividad-item">
                  <div className="tl-dot" />
                  <div>
                    <div className="tl-t">{e.resumen}</div>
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
      )}

      {tab === 'anexos' && (
        <AnexosTab
          abrirAlEntrar={anexoDesdeRiesgos}
          polizaId={d.id}
          puedeEditar={d.puede_editar}
          disponibilidad={d.anexos}
          pctIva={liq.pct_iva}
          alCambiar={recargar}
        />
      )}

      {tab === 'archivos' && (
        <ArchivosTab polizaId={d.id} puedeEditar={d.puede_editar} alCambiar={recargar} />
      )}

      {tab === 'cobros' && puede('cobros.ver') && <CobrosTab polizaId={d.id} />}

      {tab === 'bitacora' && <HistorialTab polizaId={d.id} />}

      {tab === 'siniestros' && (
        <SiniestrosTab polizaId={d.id} puedeEditar={d.puede_editar} alCambiar={recargar} />
      )}

      {tab === 'riesgos' && d.tipo === 'Colectiva' && (
        <RiesgosTab
          polizaId={d.id}
          puedeEditar={d.puede_editar}
          vigente={d.estado === 'Vigente'}
          fechaInicio={d.fecha_inicio}
          fechaFin={d.fecha_fin}
          alCambiar={recargar}
          onRegistrarAnexo={() => {
            setAnexoDesdeRiesgos(true);
            setTab('anexos');
          }}
        />
      )}

      {cancelando && (
        <CancelarPolizaDialogo
          polizaId={d.id}
          numero={d.numero}
          fechaInicio={d.fecha_inicio}
          onCerrar={() => setCancelando(false)}
          onCancelada={() => {
            setCancelando(false);
            recargar();
          }}
        />
      )}

      {reactivando && (
        <ReactivarPolizaDialogo
          polizaId={d.id}
          numero={d.numero}
          fechaCancelacion={d.cancelacion?.fecha ?? null}
          onCerrar={() => setReactivando(false)}
          onReactivada={() => {
            setReactivando(false);
            recargar();
          }}
        />
      )}
    </>
  );
}

function EnlacePoliza({ campo, label, poliza }: { campo: string; label: string; poliza: { id: number; numero: string } }) {
  return (
    <div className="info-item">
      <div className="info-l">{label}</div>
      <div className="info-v mono" data-testid={`poliza-dato-${campo}`}>
        <Link to={`/polizas/${poliza.id}`}>{poliza.numero}</Link>
      </div>
    </div>
  );
}

function InfoItem({ campo, label, value, mono }: { campo: string; label: string; value: string; mono?: boolean }) {
  return (
    <div className="info-item">
      <div className="info-l">{label}</div>
      <div className={`info-v${mono ? ' mono' : ''}`} data-testid={`poliza-dato-${campo}`}>{value}</div>
    </div>
  );
}
