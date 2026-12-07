import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { erroresPorCampo } from '../../api/aseguradoras';
import { listarSedes } from '../../api/sedes';
import { useConsulta } from '../../api/useConsulta';
import {
  BASES_COMISION,
  cambiarEstadoVendedor,
  conTipoPersona,
  crearVendedor,
  editarVendedor,
  formularioDe,
  obtenerVendedor,
  TIPOS_DOCUMENTO,
  TIPOS_PERSONA,
  validarVendedor,
  VENDEDOR_VACIO,
  type BaseComision,
  type TipoDocumento,
  type TipoPersona,
  type VendedorFormulario,
} from '../../api/vendedores';
import { usePuede } from '../../components/auth/permisos';
import Switch from '../../components/ui/Switch';
import { LIMITES } from '../../data/limites';

type CampoTexto =
  | 'nombre'
  | 'documento'
  | 'celular'
  | 'correo'
  | 'cuenta_bancaria'
  | 'sede_id'
  | 'pct_comision'
  | 'pct_iva'
  | 'pct_retencion'
  | 'pct_retencion_ica';

/**
 * HU-017 — alta y edición de un vendedor (`/configuracion/vendedores/nuevo[?id=N]`).
 *
 * Jurídica ⇒ NIT y "Es agencia" disponible (CA-3); "comisiones diferentes por año" abre la tabla
 * de porcentajes por año de vigencia (CA-5). Activar y desactivar es una acción aparte (D6).
 */
export default function VendedorFormPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const idTexto = params.get('id');
  const id = idTexto !== null && /^\d+$/.test(idTexto) ? Number(idTexto) : null;
  const editando = id !== null;
  const back = () => navigate('/configuracion/vendedores');
  // HU-049 D5: Cobros y el Técnico gestionan vendedores sin ver su esquema de comisión.
  const veComisiones = usePuede()('comisiones.ver');

  const [f, setF] = useState<VendedorFormulario>(VENDEDOR_VACIO);
  const [errores, setErrores] = useState<Record<string, string>>({});
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  const sedes = useConsulta((signal) => listarSedes('', signal), []);
  const carga = useConsulta((signal) => obtenerVendedor(id ?? 0, signal), [id], { activa: editando });

  useEffect(() => {
    if (carga.datos !== null) setF(formularioDe(carga.datos));
  }, [carga.datos]);

  const limpiarError = (...campos: string[]) =>
    setErrores((previos) => {
      const siguientes = { ...previos };
      for (const c of campos) delete siguientes[c];
      return siguientes;
    });

  const cambiar = (campo: CampoTexto, valor: string) => {
    setF((v) => ({ ...v, [campo]: valor }));
    limpiarError(campo);
  };

  const cambiarAnio = (i: number, campo: 'anio' | 'pct', valor: string) => {
    setF((v) => ({
      ...v,
      comisiones_anuales: v.comisiones_anuales.map((fila, j) => (j === i ? { ...fila, [campo]: valor } : fila)),
    }));
    limpiarError(`${campo}-${i}`, 'comisiones_anuales');
  };

  const agregarAnio = () => {
    setF((v) => {
      const siguiente = Math.max(0, ...v.comisiones_anuales.map((c) => Number(c.anio) || 0)) + 1;
      return { ...v, comisiones_anuales: [...v.comisiones_anuales, { anio: String(siguiente), pct: v.pct_comision }] };
    });
    limpiarError('comisiones_anuales');
  };

  const quitarAnio = (i: number) =>
    setF((v) => ({ ...v, comisiones_anuales: v.comisiones_anuales.filter((_, j) => j !== i) }));

  const guardar = async () => {
    setErrorGeneral(null);
    const previos = validarVendedor(f, veComisiones);
    if (Object.keys(previos).length > 0) {
      setErrores(previos);
      return;
    }
    setEnviando(true);
    try {
      if (id !== null) await editarVendedor(id, f, veComisiones);
      else await crearVendedor(f, veComisiones);
      back();
    } catch (fallo) {
      const porCampo = erroresPorCampo(fallo);
      setErrores(porCampo);
      if (Object.keys(porCampo).length === 0) {
        setErrorGeneral(fallo instanceof Error ? fallo.message : 'No se pudo guardar');
      }
    } finally {
      setEnviando(false);
    }
  };

  const alternarEstado = async () => {
    if (id === null) return;
    setErrorGeneral(null);
    setEnviando(true);
    try {
      const actualizado = await cambiarEstadoVendedor(id, !f.activo);
      setF((v) => ({ ...v, activo: actualizado.activo }));
    } catch (fallo) {
      setErrorGeneral(fallo instanceof Error ? fallo.message : 'No se pudo cambiar el estado');
    } finally {
      setEnviando(false);
    }
  };

  const error = (campo: string) =>
    errores[campo] ? (
      <span className="hint err" role="alert" data-testid={`error-${campo}`}>
        {errores[campo]}
      </span>
    ) : null;

  const input = (campo: CampoTexto, etiqueta: string, placeholder: string, req = false, tipo = 'text') => (
    <div className="field" key={campo}>
      <label className="lbl" htmlFor={`ven-${campo}`}>
        {etiqueta} {req && <span className="req">*</span>}
      </label>
      <input
        id={`ven-${campo}`}
        className={`inp${errores[campo] ? ' err' : ''}`}
        type={tipo}
        inputMode={campo.startsWith('pct_') ? 'decimal' : undefined}
        placeholder={placeholder}
        value={f[campo]}
        onChange={(e) => cambiar(campo, e.target.value)}
        maxLength={(LIMITES.vendedor as Record<string, number>)[campo]}
        aria-invalid={errores[campo] ? true : undefined}
        autoComplete="off"
        data-testid={`campo-${campo}`}
      />
      {error(campo)}
    </div>
  );

  if (editando && carga.error !== null) {
    return (
      <>
        <div className="det-back" onClick={back}>
          Volver a vendedores
        </div>
        <div className="card empty" data-testid="vendedor-error">
          {carga.error.message}
        </div>
      </>
    );
  }

  const juridica = f.tipo_persona === 'Jurídica';

  return (
    <>
      <div className="det-back" onClick={back}>
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        Volver a vendedores
      </div>

      <div className="cf-bar">
        <div>
          <div className="h1" style={{ fontSize: 19 }}>{editando ? 'Editar vendedor' : 'Nuevo vendedor'}</div>
          <div className="psub" style={{ marginTop: 2 }} data-testid="vendedor-subtitulo">
            {editando
              ? `Vendedor ${f.activo ? 'activo' : 'inactivo'} · datos y esquema de comisiones`
              : 'Datos del asesor y esquema de comisiones'}
          </div>
        </div>
        <div style={{ flex: 1 }} />
        <button className="btn btn-gh" type="button" onClick={back}>Cancelar</button>
        {editando && (
          <button
            className="btn"
            type="button"
            onClick={alternarEstado}
            disabled={enviando || carga.cargando}
            data-testid="btn-estado-vendedor"
          >
            {f.activo ? 'Desactivar' : 'Activar'}
          </button>
        )}
        <button
          className="btn btn-pri"
          type="button"
          onClick={guardar}
          disabled={enviando || (editando && carga.cargando)}
          data-testid="btn-guardar-vendedor"
        >
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
            <path d="M20 6L9 17l-5-5" />
          </svg>
          {editando ? 'Guardar cambios' : 'Crear vendedor'}
        </button>
      </div>

      {errorGeneral !== null && (
        <div className="login-err" role="alert" data-testid="vendedor-error">
          {errorGeneral}
        </div>
      )}

      <div className="cf-grid">
        <div className="card fsec">
          <div className="fsec-h">
            <div className="fsec-ic">
              <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <circle cx="12" cy="8" r="4" />
                <path d="M4 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1" />
              </svg>
            </div>
            <div>
              <div className="fsec-t">Datos principales</div>
              <div className="fsec-d">Identificación y contacto</div>
            </div>
          </div>
          <div className="fsec-b">
            <div className="fgrid">
              {input('nombre', 'Nombres', 'Nombre completo', true)}
              <div className="field">
                <label className="lbl" htmlFor="ven-tipo_persona">Tipo de persona</label>
                <select
                  id="ven-tipo_persona"
                  className="inp"
                  value={f.tipo_persona}
                  onChange={(e) => {
                    setF((v) => conTipoPersona(v, e.target.value as TipoPersona));
                    limpiarError('tipo_documento', 'es_agencia', 'documento');
                  }}
                  data-testid="campo-tipo_persona"
                >
                  {TIPOS_PERSONA.map((t) => (
                    <option key={t}>{t}</option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label className="lbl" htmlFor="ven-tipo_documento">Tipo de documento</label>
                <select
                  id="ven-tipo_documento"
                  className={`inp${errores.tipo_documento ? ' err' : ''}`}
                  value={f.tipo_documento}
                  disabled={juridica}
                  onChange={(e) => {
                    setF((v) => ({ ...v, tipo_documento: e.target.value as TipoDocumento }));
                    limpiarError('tipo_documento');
                  }}
                  data-testid="campo-tipo_documento"
                >
                  {TIPOS_DOCUMENTO.filter((t) => (juridica ? t.valor === 'NIT' : t.valor !== 'NIT')).map((t) => (
                    <option key={t.valor} value={t.valor}>
                      {t.texto}
                    </option>
                  ))}
                </select>
                {error('tipo_documento')}
              </div>
              {input('documento', 'Número de documento', juridica ? 'NNN.NNN.NNN-D' : 'Número', true)}
              {input('celular', 'Celular', '+57')}
              {input('correo', 'Email', 'correo@ejemplo.com', false, 'email')}
              {input('cuenta_bancaria', 'Cuenta bancaria', 'Nº de cuenta')}
              <div className="field">
                <label className="lbl" htmlFor="ven-sede_id">Sede <span className="req">*</span></label>
                <select
                  id="ven-sede_id"
                  className={`inp${errores.sede_id ? ' err' : ''}`}
                  value={f.sede_id}
                  onChange={(e) => cambiar('sede_id', e.target.value)}
                  aria-invalid={errores.sede_id ? true : undefined}
                  data-testid="campo-sede_id"
                >
                  <option value="">Seleccionar…</option>
                  {(sedes.datos ?? []).map((s) => (
                    <option key={s.id} value={String(s.id)}>
                      {s.nombre}
                    </option>
                  ))}
                </select>
                {error('sede_id')}
              </div>
            </div>
            {editando && f.usuario_id !== null && carga.datos?.usuario && (
              <p className="hint" data-testid="vendedor-cuenta">Cuenta enlazada: {carga.datos.usuario}</p>
            )}
          </div>
        </div>

        <div className="card fsec">
          <div className="fsec-h">
            <div className="fsec-ic">
              <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M12 1v22M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" />
              </svg>
            </div>
            <div>
              <div className="fsec-t">{veComisiones ? 'Esquema de comisiones' : 'Retenciones e impuestos'}</div>
              <div className="fsec-d">
                {veComisiones ? 'Porcentajes y retenciones' : 'El porcentaje de comisión lo configura el Administrador'}
              </div>
            </div>
          </div>
          <div className="fsec-b">
            <div className="fgrid">
              {veComisiones && input('pct_comision', '% Comisión', '0.00', true)}
              {veComisiones && (
                <div className="field">
                  <label className="lbl" htmlFor="ven-base_comision">Calcular comisión sobre</label>
                  <select
                    id="ven-base_comision"
                    className="inp"
                    value={f.base_comision}
                    onChange={(e) => setF((v) => ({ ...v, base_comision: e.target.value as BaseComision }))}
                    data-testid="campo-base_comision"
                  >
                    {BASES_COMISION.map((b) => (
                      <option key={b.valor} value={b.valor}>
                        {b.texto}
                      </option>
                    ))}
                  </select>
                </div>
              )}
              {input('pct_retencion', '% Retención', '0.00')}
              {input('pct_retencion_ica', '% Retención ICA', '0.00')}
              {input('pct_iva', '% IVA', '19.00')}
            </div>
            <div className="trow" style={{ marginTop: 6 }}>
              <span className="trow-l">
                Es agencia
                {!juridica && <span className="hint" style={{ display: 'block' }}>Sólo para persona jurídica</span>}
              </span>
              <Switch
                on={f.es_agencia}
                onToggle={() => {
                  setF((v) => ({ ...v, es_agencia: !v.es_agencia }));
                  limpiarError('es_agencia');
                }}
                disabled={!juridica}
                label="Es agencia"
                testId="switch-es-agencia"
              />
            </div>
            {error('es_agencia')}
            {veComisiones && (
              <div className="trow">
                <span className="trow-l">Comisiones diferentes por año</span>
                <Switch
                  on={f.comisiones_por_anio}
                  onToggle={() => {
                    setF((v) => ({ ...v, comisiones_por_anio: !v.comisiones_por_anio }));
                    limpiarError('comisiones_anuales');
                  }}
                  label="Comisiones diferentes por año"
                  testId="switch-comisiones-por-anio"
                />
              </div>
            )}
            {veComisiones && f.comisiones_por_anio && (
              <div style={{ marginTop: 10 }} data-testid="vendedor-anios">
                <p className="hint">
                  Año 1 es la emisión original; 2, la primera renovación… El último año definido rige en adelante.
                </p>
                {f.comisiones_anuales.length > 0 && (
                  <table className="tbl">
                    <thead>
                      <tr>
                        <th>Año de vigencia</th>
                        <th>% Comisión</th>
                        <th style={{ width: 50 }} />
                      </tr>
                    </thead>
                    <tbody>
                      {f.comisiones_anuales.map((fila, i) => (
                        <tr key={i} data-testid="vendedor-anio-fila">
                          <td>
                            <input
                              className={`inp${errores[`anio-${i}`] ? ' err' : ''}`}
                              inputMode="numeric"
                              aria-label={`Año de la fila ${i + 1}`}
                              value={fila.anio}
                              onChange={(e) => cambiarAnio(i, 'anio', e.target.value)}
                              data-testid={`campo-anio-${i}`}
                            />
                            {error(`anio-${i}`)}
                          </td>
                          <td>
                            <input
                              className={`inp${errores[`pct-${i}`] ? ' err' : ''}`}
                              inputMode="decimal"
                              aria-label={`Porcentaje del año de la fila ${i + 1}`}
                              value={fila.pct}
                              onChange={(e) => cambiarAnio(i, 'pct', e.target.value)}
                              data-testid={`campo-pct-${i}`}
                            />
                            {error(`pct-${i}`)}
                          </td>
                          <td>
                            <button
                              className="actbtn"
                              type="button"
                              aria-label={`Quitar el año de la fila ${i + 1}`}
                              onClick={() => quitarAnio(i)}
                            >
                              ×
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
                {error('comisiones_anuales')}
                <button className="btn btn-sm" type="button" onClick={agregarAnio} data-testid="btn-agregar-anio" style={{ marginTop: 8 }}>
                  Agregar año
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </>
  );
}
