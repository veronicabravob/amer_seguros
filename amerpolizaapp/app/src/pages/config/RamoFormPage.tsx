import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { erroresPorCampo, listarAseguradoras, MENSAJE_OBLIGATORIO } from '../../api/aseguradoras';
import {
  actualizarRamo,
  cambiarEstadoRamo,
  crearRamo,
  eliminarRamo,
  listarRamosPrincipales,
  obtenerRamo,
  type RamoEntrada,
} from '../../api/ramos';
import { useConsulta } from '../../api/useConsulta';
import { usePuede } from '../../components/auth/permisos';
import Modal from '../../components/ui/Modal';
import Switch from '../../components/ui/Switch';
import { fmt } from '../../data/helpers';
import { LIMITES } from '../../data/limites';

/** Una fila editable de la tabla de comisiones. `clave` sólo identifica la fila en React. */
type FilaComision = { clave: number; aseguradora_id: string; pct: string; gastos_defecto: string };

const SIN_ASEGURADORA = 'Selecciona la aseguradora de cada fila';

/**
 * Texto decimal para el API: acepta coma decimal y, en dinero, el punto de miles
 * ("45.000" → "45000"; "45000.50" se respeta).
 */
function decimal(texto: string, esDinero = false): string {
  let limpio = texto.trim();
  if (esDinero) {
    limpio = limpio.replace(/[\s$]/g, '');
    if (/^\d{1,3}(\.\d{3})+(,\d+)?$/.test(limpio)) limpio = limpio.replace(/\./g, '');
  }
  return limpio.replace(',', '.');
}

/** "45000.00" → "45000": los gastos son pesos y se muestran sin centavos si no los hay. */
function sinCentavosVacios(valor: string): string {
  return valor.replace(/\.00$/, '');
}

export default function RamoFormPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const idTexto = params.get('id');
  const id = idTexto !== null && /^\d+$/.test(idTexto) ? Number(idTexto) : null;
  const editando = id !== null;
  const back = () => navigate('/configuracion/ramos');
  // HU-049 D5: el Técnico gestiona ramos sin ver comisiones; el API conserva las guardadas.
  const veComisiones = usePuede()('comisiones.ver');

  /** Id del ramo principal elegido, como texto del `<select>` (`''` sin elegir). */
  const [ramoPrincipal, setRamoPrincipal] = useState('');
  const [subramo, setSubramo] = useState('');
  const [ivaGastos, setIvaGastos] = useState(false);
  const [aplicaIva, setAplicaIva] = useState(true);
  const [mostrarMapa, setMostrarMapa] = useState(true);
  const [filas, setFilas] = useState<FilaComision[]>([]);
  const [activo, setActivo] = useState(true);
  const [errores, setErrores] = useState<Record<string, string>>({});
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [confirmarEliminar, setConfirmarEliminar] = useState(false);
  const siguienteClave = useRef(1);

  const aseguradoras = useConsulta((signal) => listarAseguradoras({ activa: true }, signal), []);
  // HU-005 D13: el ramo principal sale del catálogo configurable, sólo los activos.
  const principales = useConsulta((signal) => listarRamosPrincipales({ activo: true }, signal), []);
  const carga = useConsulta((signal) => obtenerRamo(id ?? 0, signal), [id], { activa: editando });

  useEffect(() => {
    const ramo = carga.datos;
    if (ramo === null) return;
    setRamoPrincipal(String(ramo.ramo_principal_id));
    setSubramo(ramo.subramo);
    setIvaGastos(ramo.calcular_iva_gastos);
    setAplicaIva(ramo.aplica_iva);
    setMostrarMapa(ramo.mostrar_mapa_oportunidad);
    setActivo(ramo.activo);
    setFilas(
      ramo.comisiones.map((c) => ({
        clave: siguienteClave.current++,
        aseguradora_id: String(c.aseguradora_id),
        // Sin `comisiones.ver` el API las entrega en `null` y no se muestran (HU-049 D5).
        pct: c.pct ?? '',
        gastos_defecto: sinCentavosVacios(c.gastos_defecto ?? '0'),
      })),
    );
  }, [carga.datos]);

  // Opciones: las aseguradoras activas y, al editar, las ya asociadas aunque estén inactivas.
  const opciones = useMemo(() => {
    const lista = (aseguradoras.datos ?? []).map((a) => ({
      id: a.id,
      nombre: a.nombre,
      pct_iva: a.pct_iva,
    }));
    for (const c of carga.datos?.comisiones ?? []) {
      if (!lista.some((a) => a.id === c.aseguradora_id)) {
        lista.push({
          id: c.aseguradora_id,
          nombre: `${c.aseguradora_nombre} (inactiva)`,
          pct_iva: c.aseguradora_pct_iva,
        });
      }
    }
    return lista;
  }, [aseguradoras.datos, carga.datos]);

  // Opciones de ramo principal: los activos y, al editar, el que el ramo ya tiene aunque se haya
  // inactivado (igual que las aseguradoras).
  const opcionesPrincipal = useMemo(() => {
    const lista = (principales.datos ?? []).map((p) => ({ id: p.id, nombre: p.nombre }));
    const actual = carga.datos;
    if (actual && !lista.some((p) => p.id === actual.ramo_principal_id)) {
      // Mientras el catálogo carga, el del ramo se muestra con su nombre tal cual.
      const sufijo = principales.datos === null ? '' : ' (inactivo)';
      lista.push({ id: actual.ramo_principal_id, nombre: `${actual.ramo_principal}${sufijo}` });
    }
    return lista;
  }, [principales.datos, carga.datos]);

  const quitarError = (campo: string) =>
    setErrores((previos) => {
      const siguientes = { ...previos };
      delete siguientes[campo];
      return siguientes;
    });

  const cambiarFila = (clave: number, cambio: Partial<FilaComision>) => {
    setFilas((actuales) => actuales.map((f) => (f.clave === clave ? { ...f, ...cambio } : f)));
    quitarError('comisiones');
  };

  const agregarFila = () => {
    setFilas((actuales) => [
      ...actuales,
      { clave: siguienteClave.current++, aseguradora_id: '', pct: '', gastos_defecto: '0' },
    ]);
  };

  const quitarFila = (clave: number) => {
    setFilas((actuales) => actuales.filter((f) => f.clave !== clave));
    quitarError('comisiones');
  };

  const fallar = (fallo: unknown, mensaje: string) => {
    const porCampo = erroresPorCampo(fallo);
    setErrores(porCampo);
    if (Object.keys(porCampo).length === 0) {
      setErrorGeneral(fallo instanceof Error ? fallo.message : mensaje);
    }
  };

  const guardar = async () => {
    setErrorGeneral(null);
    const faltantes: Record<string, string> = {};
    if (ramoPrincipal === '') faltantes.ramo_principal = MENSAJE_OBLIGATORIO;
    if (subramo.trim() === '') faltantes.subramo = MENSAJE_OBLIGATORIO;
    if (filas.some((f) => f.aseguradora_id === '')) faltantes.comisiones = SIN_ASEGURADORA;
    if (Object.keys(faltantes).length > 0) {
      setErrores(faltantes);
      return;
    }
    const datos: RamoEntrada = {
      ramo_principal_id: Number(ramoPrincipal),
      subramo,
      calcular_iva_gastos: ivaGastos,
      aplica_iva: aplicaIva,
      mostrar_mapa_oportunidad: mostrarMapa,
      comisiones: filas.map((f) =>
        veComisiones
          ? {
              aseguradora_id: Number(f.aseguradora_id),
              pct: decimal(f.pct),
              gastos_defecto: decimal(f.gastos_defecto, true) || '0',
            }
          : { aseguradora_id: Number(f.aseguradora_id) },
      ),
    };
    setEnviando(true);
    try {
      if (id !== null) await actualizarRamo(id, datos);
      else await crearRamo(datos);
      back();
    } catch (fallo) {
      fallar(fallo, 'No se pudo guardar el ramo');
    } finally {
      setEnviando(false);
    }
  };

  const alternarEstado = async () => {
    if (id === null) return;
    setErrorGeneral(null);
    setEnviando(true);
    try {
      setActivo((await cambiarEstadoRamo(id, !activo)).activo);
    } catch (fallo) {
      fallar(fallo, 'No se pudo cambiar el estado');
    } finally {
      setEnviando(false);
    }
  };

  const eliminar = async () => {
    if (id === null) return;
    setConfirmarEliminar(false);
    setErrorGeneral(null);
    setEnviando(true);
    try {
      await eliminarRamo(id);
      back();
    } catch (fallo) {
      fallar(fallo, 'No se pudo eliminar el ramo');
    } finally {
      setEnviando(false);
    }
  };

  if (editando && carga.error !== null) {
    return (
      <>
        <div className="det-back" onClick={back}>
          Volver a ramos
        </div>
        <div className="card empty" data-testid="ramo-error">
          {carga.error.message}
        </div>
      </>
    );
  }

  const ocupado = enviando || (editando && carga.cargando);

  return (
    <>
      <div className="det-back" onClick={back}>
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        Volver a ramos
      </div>

      <div className="cf-bar">
        <div>
          <div className="h1" style={{ fontSize: 19 }}>{editando ? 'Editar ramo' : 'Nuevo ramo'}</div>
          <div className="psub" style={{ marginTop: 2 }}>
            {editando
              ? `${activo ? 'Activo' : 'Inactivo'} · línea de negocio y comisiones por aseguradora`
              : 'Línea de negocio y comisiones por aseguradora'}
          </div>
        </div>
        <div style={{ flex: 1 }} />
        <button className="btn btn-gh" onClick={back} type="button">Cancelar</button>
        {editando && (
          <>
            <button
              className="btn"
              type="button"
              onClick={() => setConfirmarEliminar(true)}
              disabled={ocupado}
              data-testid="btn-eliminar-ramo"
            >
              Eliminar
            </button>
            <button
              className="btn"
              type="button"
              onClick={alternarEstado}
              disabled={ocupado}
              data-testid="btn-estado-ramo"
            >
              {activo ? 'Inactivar' : 'Activar'}
            </button>
          </>
        )}
        <button
          className="btn btn-pri"
          onClick={guardar}
          type="button"
          disabled={ocupado}
          data-testid="btn-guardar-ramo"
        >
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
            <path d="M20 6L9 17l-5-5" />
          </svg>
          {editando ? 'Guardar cambios' : 'Crear ramo'}
        </button>
      </div>

      {errorGeneral !== null && (
        <div className="login-err" role="alert" data-testid="ramo-error">
          {errorGeneral}
        </div>
      )}

      <div className="cf-grid">
        <div className="card fsec">
          <div className="fsec-h">
            <div className="fsec-ic">
              <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <rect x="3" y="3" width="7" height="7" rx="1.5" />
                <rect x="14" y="3" width="7" height="7" rx="1.5" />
                <rect x="3" y="14" width="7" height="7" rx="1.5" />
                <rect x="14" y="14" width="7" height="7" rx="1.5" />
              </svg>
            </div>
            <div>
              <div className="fsec-t">Datos principales</div>
              <div className="fsec-d">Ramo, subramo y opciones de cálculo</div>
            </div>
          </div>
          <div className="fsec-b">
            <div className="fgrid">
              <div className="field">
                <label className="lbl" htmlFor="ramo-principal">
                  Ramo principal <span className="req">*</span>
                </label>
                <select
                  id="ramo-principal"
                  className={`inp${errores.ramo_principal ? ' err' : ''}`}
                  value={ramoPrincipal}
                  onChange={(e) => {
                    setRamoPrincipal(e.target.value);
                    quitarError('ramo_principal');
                    quitarError('subramo');
                  }}
                  aria-invalid={errores.ramo_principal ? true : undefined}
                  data-testid="campo-ramo_principal"
                >
                  <option value="">Seleccionar…</option>
                  {opcionesPrincipal.map((p) => (
                    <option key={p.id} value={String(p.id)}>{p.nombre}</option>
                  ))}
                </select>
                {errores.ramo_principal && (
                  <span className="hint err" role="alert" data-testid="error-ramo_principal">
                    {errores.ramo_principal}
                  </span>
                )}
              </div>
              <div className="field">
                <label className="lbl" htmlFor="ramo-subramo">
                  Subramo <span className="req">*</span>
                </label>
                <input
                  id="ramo-subramo"
                  className={`inp${errores.subramo ? ' err' : ''}`}
                  placeholder="Ej. Livianos, Pesados, Grupo…"
                  value={subramo}
                  onChange={(e) => {
                    setSubramo(e.target.value);
                    quitarError('subramo');
                  }}
                  maxLength={LIMITES.ramo.subramo}
                  aria-invalid={errores.subramo ? true : undefined}
                  data-testid="campo-subramo"
                />
                {errores.subramo && (
                  <span className="hint err" role="alert" data-testid="error-subramo">
                    {errores.subramo}
                  </span>
                )}
              </div>
            </div>
            <div className="trow" style={{ marginTop: 6 }} data-testid="switch-aplica-iva">
              <span className="trow-l">Aplica IVA a la prima</span>
              <Switch on={aplicaIva} onToggle={() => setAplicaIva((v) => !v)} />
            </div>
            <div className="trow" data-testid="switch-iva-gastos">
              <span className="trow-l">Calcular IVA a gastos de expedición</span>
              <Switch on={ivaGastos} onToggle={() => setIvaGastos((v) => !v)} />
            </div>
            <div className="trow" style={{ borderBottom: 'none' }} data-testid="switch-mapa">
              <span className="trow-l">Mostrar en mapa de oportunidad</span>
              <Switch on={mostrarMapa} onToggle={() => setMostrarMapa((v) => !v)} />
            </div>
          </div>
        </div>

        <div className="card fsec">
          <div className="fsec-h">
            <div className="fsec-ic">
              <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M12 1v22M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" />
              </svg>
            </div>
            <div style={{ flex: 1 }}>
              <div className="fsec-t">{veComisiones ? 'Comisiones por aseguradora' : 'Aseguradoras del ramo'}</div>
              <div className="fsec-d">
                {veComisiones
                  ? 'Define IVA, comisión y gastos por defecto por cada compañía'
                  : 'Las comisiones y los gastos por defecto los configura el Administrador'}
              </div>
            </div>
            <button
              className="btn btn-sm"
              type="button"
              onClick={agregarFila}
              data-testid="btn-agregar-comision"
            >
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
                <path d="M12 5v14M5 12h14" />
              </svg>
              Agregar
            </button>
          </div>
          <div className="fsec-b" style={{ padding: 0 }}>
            {errores.comisiones && (
              <div style={{ padding: '10px 16px 0' }}>
                <span className="hint err" role="alert" data-testid="error-comisiones">
                  {errores.comisiones}
                </span>
              </div>
            )}
            {filas.length === 0 ? (
              <div className="empty" style={{ padding: 30 }}>
                {veComisiones
                  ? 'Sin aseguradoras asociadas. Usa “Agregar” para definir su comisión.'
                  : 'Sin aseguradoras asociadas. Usa “Agregar” para asociarlas.'}
              </div>
            ) : (
              <table className="tbl">
                <thead>
                  <tr>
                    <th>Aseguradora</th>
                    <th>% IVA</th>
                    {veComisiones && <th>% Comisión</th>}
                    {veComisiones && <th>Gastos por defecto</th>}
                    <th style={{ width: 50 }} />
                  </tr>
                </thead>
                <tbody>
                  {filas.map((f, i) => {
                    const elegida = opciones.find((a) => String(a.id) === f.aseguradora_id);
                    const gastos = Number(decimal(f.gastos_defecto, true));
                    return (
                      <tr className="prow" key={f.clave} data-testid="comision-fila">
                        <td>
                          <select
                            className="sel"
                            aria-label={`Aseguradora de la fila ${i + 1}`}
                            value={f.aseguradora_id}
                            onChange={(e) => cambiarFila(f.clave, { aseguradora_id: e.target.value })}
                            data-testid="comision-aseguradora"
                          >
                            <option value="">Seleccionar…</option>
                            {opciones.map((a) => (
                              <option key={a.id} value={String(a.id)}>{a.nombre}</option>
                            ))}
                          </select>
                        </td>
                        <td className="money">{elegida ? `${elegida.pct_iva}%` : '—'}</td>
                        {veComisiones && (
                          <td>
                            <input
                              className="inp"
                              style={{ height: 34, width: 90 }}
                              inputMode="decimal"
                              placeholder="0.00"
                              aria-label={`% comisión de la fila ${i + 1}`}
                              value={f.pct}
                              onChange={(e) => cambiarFila(f.clave, { pct: e.target.value })}
                              data-testid="comision-pct"
                            />
                          </td>
                        )}
                        {veComisiones && (
                          <td>
                            <input
                              className="inp"
                              style={{ height: 34, width: 120 }}
                              inputMode="decimal"
                              placeholder="0"
                              aria-label={`Gastos por defecto de la fila ${i + 1}`}
                              title={Number.isFinite(gastos) ? fmt(gastos) : undefined}
                              value={f.gastos_defecto}
                              onChange={(e) => cambiarFila(f.clave, { gastos_defecto: e.target.value })}
                              data-testid="comision-gastos"
                            />
                          </td>
                        )}
                        <td>
                          <button
                            className="actbtn"
                            type="button"
                            aria-label={`Quitar la fila ${i + 1}`}
                            onClick={() => quitarFila(f.clave)}
                            data-testid="comision-quitar"
                          >
                            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                              <path d="M18 6L6 18M6 6l12 12" />
                            </svg>
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>
        </div>
      </div>

      {confirmarEliminar && (
        <Modal title="Eliminar ramo" onClose={() => setConfirmarEliminar(false)}>
          <p className="psub" style={{ marginBottom: 16 }}>
            Se eliminará “{subramo}”. Un ramo con pólizas no se puede eliminar: sólo inactivar.
          </p>
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10 }}>
            <button className="btn btn-gh" type="button" onClick={() => setConfirmarEliminar(false)}>
              Cancelar
            </button>
            <button
              className="btn btn-pri"
              type="button"
              onClick={eliminar}
              data-testid="btn-confirmar-eliminar"
            >
              Eliminar
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}
