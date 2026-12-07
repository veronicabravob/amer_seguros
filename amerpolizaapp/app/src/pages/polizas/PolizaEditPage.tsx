/**
 * HU-056 — «Editar póliza» (`/polizas/:id/editar`): corrige una póliza emitida.
 *
 * Formulario largo por secciones (como `VendedorFormPage`) con los campos del asistente de
 * emisión. Envía sólo lo que cambió (`PATCH /api/polizas/{id}`); el backend re-liquida, mueve las
 * cuotas sin abonos y deja la edición en el historial. Los bloqueos (cancelada, renovada,
 * aseguradora con giros, riesgos) deshabilitan sus campos y se explican arriba.
 */

import { useEffect, useMemo, useState, type ReactNode } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { erroresPorCampo } from '../../api/aseguradoras';
import {
  MISMA_PERSONA,
  cuerpoDeEdicion,
  editarPoliza,
  formularioDeEdicion,
  motivosDeBloqueo,
  obtenerEdicion,
  validarEdicion,
  type CampoEdicion,
  type FormularioEdicion,
} from '../../api/edicion';
import { CRITERIOS_AGRUPACION, MAX_OBSERVACIONES, TIPOS_COLECTIVO, soloDigitos } from '../../api/emision';
import { PERIODICIDADES, type Periodicidad } from '../../api/expediente';
import { useConsulta } from '../../api/useConsulta';
import Switch from '../../components/ui/Switch';
import { DIGITOS_CONTEO, LIMITES } from '../../data/limites';
import { pesos } from '../../data/helpers';
import BuscadorCliente from './BuscadorCliente';

/** "1234567" → "1.234.567" para mostrar en el campo. */
const miles = (digitos: string) => (digitos === '' ? '' : new Intl.NumberFormat('es-CO').format(Number(digitos)));

type Errores = Partial<Record<CampoEdicion, string>>;

export default function PolizaEditPage() {
  const navigate = useNavigate();
  const { id } = useParams<{ id: string }>();
  const polizaId = Number(id);
  const valido = Number.isInteger(polizaId) && polizaId > 0;
  const carga = useConsulta((signal) => obtenerEdicion(polizaId, signal), [polizaId], { activa: valido });
  const datos = carga.datos;

  const [form, setForm] = useState<FormularioEdicion | null>(null);
  const [original, setOriginal] = useState<FormularioEdicion | null>(null);
  const [errores, setErrores] = useState<Errores>({});
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  useEffect(() => {
    if (datos === null) return;
    const inicial = formularioDeEdicion(datos);
    setForm(inicial);
    setOriginal(inicial);
  }, [datos]);

  const ramosDeAseguradora = useMemo(
    () => (datos?.opciones.ramos ?? []).filter((r) => form?.aseguradora_id != null && r.aseguradoras.includes(form.aseguradora_id)),
    [datos, form?.aseguradora_id],
  );

  const volver = () => navigate(`/polizas/${polizaId}`);

  if (!valido || carga.error?.estado === 404) {
    return (
      <div className="card empty" data-testid="poliza-no-encontrada">
        Póliza no encontrada
        <div style={{ marginTop: 12 }}>
          <Link to="/polizas" className="btn btn-sm">Volver al listado</Link>
        </div>
      </div>
    );
  }
  if (carga.error !== null) {
    return (
      <div className="card empty" data-testid="edicion-error-carga">
        {carga.error.message}
        <div style={{ marginTop: 12 }}>
          <button className="btn btn-sm" type="button" onClick={volver}>Volver a la póliza</button>
        </div>
      </div>
    );
  }
  if (datos === null || form === null || original === null) {
    return <div className="card empty">Cargando póliza…</div>;
  }

  const tipo = datos.valores.tipo;
  const b = datos.bloqueos;
  const motivos = motivosDeBloqueo(b);
  const ramo = datos.opciones.ramos.find((r) => r.id === form.ramo_id) ?? null;

  function cambiar<K extends CampoEdicion>(campo: K, valor: FormularioEdicion[K]) {
    setForm((f) => (f === null ? f : { ...f, [campo]: valor }));
    setErrores((e) => ({ ...e, [campo]: undefined }));
    setErrorGeneral(null);
  }

  function cambiarAseguradora(valor: string) {
    const aseguradora = valor === '' ? null : Number(valor);
    setForm((f) => {
      if (f === null) return f;
      const sigue = (datos?.opciones.ramos ?? []).some((r) => r.id === f.ramo_id && aseguradora !== null && r.aseguradoras.includes(aseguradora));
      return { ...f, aseguradora_id: aseguradora, ramo_id: sigue ? f.ramo_id : null };
    });
    setErrores((e) => ({ ...e, aseguradora_id: undefined, ramo_id: undefined }));
  }

  async function guardar() {
    if (form === null || original === null) return;
    const locales = validarEdicion(form, original, tipo);
    if (Object.keys(locales).length > 0) {
      setErrores(locales);
      return;
    }
    const cuerpo = cuerpoDeEdicion(form, original);
    if (Object.keys(cuerpo).length === 0) {
      setErrorGeneral('No cambiaste ningún dato.');
      return;
    }
    setEnviando(true);
    try {
      await editarPoliza(polizaId, cuerpo);
      navigate(`/polizas/${polizaId}`, { state: { editada: true } });
    } catch (fallo) {
      const porCampo = erroresPorCampo(fallo);
      setErrores(porCampo);
      if (Object.keys(porCampo).length === 0) {
        setErrorGeneral(fallo instanceof Error ? fallo.message : 'No se pudo guardar la póliza');
      } else {
        // Un 409 con campo (número duplicado, bloqueo) también se ve arriba.
        setErrorGeneral(Object.values(porCampo)[0] ?? null);
      }
    } finally {
      setEnviando(false);
    }
  }

  const err = (campo: CampoEdicion) => errores[campo];
  const clase = (campo: CampoEdicion, extra = '') => `inp${extra}${err(campo) ? ' err' : ''}`;

  return (
    <>
      <div className="det-back" onClick={volver} role="link" data-testid="btn-volver-poliza">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        Volver a la póliza
      </div>

      <div className="cf-bar">
        <div>
          <div className="h1" style={{ fontSize: 19 }}>Editar póliza <span className="mono">{original.numero}</span></div>
          <div className="psub" style={{ marginTop: 2 }}>
            {tipo} · {datos.estado} · los pagos registrados no cambian
          </div>
        </div>
        <div style={{ flex: 1 }} />
        <button className="btn btn-gh" type="button" onClick={volver}>Cancelar</button>
        <button className="btn btn-pri" type="button" onClick={guardar} disabled={enviando} data-testid="btn-guardar-edicion">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
            <path d="M20 6L9 17l-5-5" />
          </svg>
          {enviando ? 'Guardando…' : 'Guardar cambios'}
        </button>
      </div>

      {errorGeneral !== null && (
        <div className="login-err" role="alert" data-testid="edicion-error">
          {errorGeneral}
        </div>
      )}
      {motivos.length > 0 && (
        <div className="aviso-wn" role="status" data-testid="edicion-bloqueos">
          <div>
            {motivos.map((m) => (
              <div key={m}>{m}</div>
            ))}
          </div>
        </div>
      )}

      <div className="cf-grid">
        <Seccion titulo="Identificación" descripcion="Número, partes, aseguradora y ramo">
          <div className="fgrid">
            <Campo id="numero" label="Número de póliza" requerido error={err('numero')}>
              <input
                id="numero"
                className={clase('numero')}
                value={form.numero}
                onChange={(e) => cambiar('numero', e.target.value)}
                maxLength={LIMITES.poliza.numero}
                data-testid="campo-numero"
              />
            </Campo>
            <Campo id="cliente" label="Tomador" requerido error={err('cliente_id')} testError="cliente_id">
              <BuscadorCliente
                id="cliente"
                testId="campo-cliente_id"
                valor={form.cliente_nombre}
                seleccionado={form.cliente_id !== null}
                error={!!err('cliente_id')}
                onElegir={(clienteId, nombre) => {
                  cambiar('cliente_id', clienteId);
                  setForm((f) => (f === null ? f : { ...f, cliente_nombre: nombre }));
                }}
                onEscribir={(texto) => setForm((f) => (f === null ? f : { ...f, cliente_id: null, cliente_nombre: texto }))}
              />
            </Campo>
            <Campo id="relacion_asegurado" label="Relación tomador / asegurado" error={err('relacion_asegurado')}>
              <select
                id="relacion_asegurado"
                className="inp"
                value={form.relacion_asegurado}
                onChange={(e) => cambiar('relacion_asegurado', e.target.value)}
                data-testid="campo-relacion_asegurado"
              >
                {datos.opciones.relaciones.map((r) => (
                  <option key={r} value={r}>{r === MISMA_PERSONA ? 'El asegurado es el mismo tomador' : r}</option>
                ))}
              </select>
            </Campo>
            {form.relacion_asegurado !== MISMA_PERSONA && (
              <Campo id="asegurado" label="Asegurado" requerido error={err('asegurado_id')} testError="asegurado_id">
                <BuscadorCliente
                  id="asegurado"
                  testId="campo-asegurado_id"
                  valor={form.asegurado_nombre}
                  seleccionado={form.asegurado_id !== null}
                  error={!!err('asegurado_id')}
                  onElegir={(clienteId, nombre) => {
                    cambiar('asegurado_id', clienteId);
                    setForm((f) => (f === null ? f : { ...f, asegurado_nombre: nombre }));
                  }}
                  onEscribir={(texto) => setForm((f) => (f === null ? f : { ...f, asegurado_id: null, asegurado_nombre: texto }))}
                />
              </Campo>
            )}
            <Campo id="aseguradora" label="Aseguradora" requerido error={err('aseguradora_id')} testError="aseguradora_id">
              <select
                id="aseguradora"
                className={clase('aseguradora_id')}
                value={form.aseguradora_id ?? ''}
                onChange={(e) => cambiarAseguradora(e.target.value)}
                disabled={b.aseguradora !== ''}
                title={b.aseguradora || undefined}
                data-testid="campo-aseguradora_id"
              >
                <option value="">Seleccionar…</option>
                {datos.opciones.aseguradoras.map((a) => (
                  <option key={a.id} value={a.id}>{a.nombre}{a.activa ? '' : ' (inactiva)'}</option>
                ))}
              </select>
            </Campo>
            <Campo id="ramo" label="Ramo" requerido error={err('ramo_id')} testError="ramo_id">
              <select
                id="ramo"
                className={clase('ramo_id')}
                value={form.ramo_id ?? ''}
                onChange={(e) => cambiar('ramo_id', e.target.value === '' ? null : Number(e.target.value))}
                disabled={b.ramo !== ''}
                title={b.ramo || undefined}
                data-testid="campo-ramo_id"
              >
                <option value="">Seleccionar…</option>
                {ramosDeAseguradora.map((r) => (
                  <option key={r.id} value={r.id}>{r.nombre}{r.activo ? '' : ' (inactivo)'}</option>
                ))}
              </select>
            </Campo>
            {tipo === 'Colectiva' && (
              <>
                <Campo id="tipo_colectivo" label="Tipo de colectivo" requerido error={err('tipo_colectivo')}>
                  <select
                    id="tipo_colectivo"
                    className={clase('tipo_colectivo')}
                    value={form.tipo_colectivo}
                    onChange={(e) => cambiar('tipo_colectivo', e.target.value)}
                    data-testid="campo-tipo_colectivo"
                  >
                    <option value="">Seleccionar…</option>
                    {TIPOS_COLECTIVO.map((t) => <option key={t}>{t}</option>)}
                  </select>
                </Campo>
                <Campo id="numero_asegurados" label="Número de asegurados" error={err('numero_asegurados') ?? (b.asegurados || undefined)} aviso={b.asegurados !== '' && !err('numero_asegurados')}>
                  <input
                    id="numero_asegurados"
                    className={clase('numero_asegurados')}
                    inputMode="numeric"
                    value={form.numero_asegurados}
                    onChange={(e) => cambiar('numero_asegurados', soloDigitos(e.target.value))}
                    readOnly={b.asegurados !== ''}
                    maxLength={DIGITOS_CONTEO}
                    data-testid="campo-numero_asegurados"
                  />
                </Campo>
              </>
            )}
            {tipo === 'Agrupadora' && (
              <>
                <Campo id="criterio_agrupacion" label="Criterio de agrupación" requerido error={err('criterio_agrupacion')}>
                  <select
                    id="criterio_agrupacion"
                    className={clase('criterio_agrupacion')}
                    value={form.criterio_agrupacion}
                    onChange={(e) => cambiar('criterio_agrupacion', e.target.value)}
                    data-testid="campo-criterio_agrupacion"
                  >
                    <option value="">Seleccionar…</option>
                    {CRITERIOS_AGRUPACION.map((c) => <option key={c}>{c}</option>)}
                  </select>
                </Campo>
                <Campo id="polizas_a_agrupar" label="Nº de pólizas a agrupar" error={err('polizas_a_agrupar')}>
                  <input
                    id="polizas_a_agrupar"
                    className={clase('polizas_a_agrupar')}
                    inputMode="numeric"
                    value={form.polizas_a_agrupar}
                    onChange={(e) => cambiar('polizas_a_agrupar', soloDigitos(e.target.value))}
                    maxLength={DIGITOS_CONTEO}
                    data-testid="campo-polizas_a_agrupar"
                  />
                </Campo>
              </>
            )}
          </div>
        </Seccion>

        <Seccion titulo="Vigencia y riesgo" descripcion="Fechas, renovación, riesgo y beneficiario">
          <div className="fgrid">
            <Campo id="fecha_inicio" label="Fecha de inicio" requerido error={err('fecha_inicio')}>
              <input
                id="fecha_inicio"
                type="date"
                className={clase('fecha_inicio')}
                value={form.fecha_inicio}
                onChange={(e) => cambiar('fecha_inicio', e.target.value)}
                disabled={b.vigencia !== ''}
                title={b.vigencia || undefined}
                data-testid="campo-fecha_inicio"
              />
            </Campo>
            <Campo id="fecha_fin" label="Fecha de fin" requerido error={err('fecha_fin')}>
              <input
                id="fecha_fin"
                type="date"
                className={clase('fecha_fin')}
                value={form.fecha_fin}
                onChange={(e) => cambiar('fecha_fin', e.target.value)}
                disabled={b.vigencia !== ''}
                title={b.vigencia || undefined}
                data-testid="campo-fecha_fin"
              />
            </Campo>
            <Campo id="fecha_expedicion" label="Fecha de expedición" requerido error={err('fecha_expedicion')}>
              <input
                id="fecha_expedicion"
                type="date"
                className={clase('fecha_expedicion')}
                value={form.fecha_expedicion}
                onChange={(e) => cambiar('fecha_expedicion', e.target.value)}
                data-testid="campo-fecha_expedicion"
              />
            </Campo>
            <div className="field">
              <label className="lbl">¿Es renovable?</label>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10, height: 42 }}>
                <Switch on={form.renovable} onToggle={() => cambiar('renovable', !form.renovable)} label="Es renovable" testId="campo-renovable" />
                <span style={{ fontSize: 13, color: 'var(--ink2)' }}>{form.renovable ? 'Sí — aviso 30 días antes' : 'No'}</span>
              </div>
            </div>
            <div className="field full">
              <label className="lbl" htmlFor="riesgo">
                {tipo === 'Individual' ? 'Riesgo (placa, dirección, contrato…)' : tipo === 'Colectiva' ? 'Descripción del grupo asegurado' : 'Alcance de la agrupación'}
                {tipo === 'Individual' && <> <span className="req">*</span></>}
              </label>
              <input
                id="riesgo"
                className={clase('riesgo')}
                value={form.riesgo}
                onChange={(e) => cambiar('riesgo', e.target.value)}
                maxLength={LIMITES.poliza.riesgo}
                data-testid="campo-riesgo"
              />
              {err('riesgo') && <span className="hint err" role="alert" data-testid="error-riesgo">{err('riesgo')}</span>}
            </div>
            {ramo?.admite_beneficiario && (
              <>
                <Campo id="beneficiario_oneroso_nombre" label="Beneficiario oneroso" error={err('beneficiario_oneroso_nombre')}>
                  <input
                    id="beneficiario_oneroso_nombre"
                    className={clase('beneficiario_oneroso_nombre')}
                    value={form.beneficiario_oneroso_nombre}
                    onChange={(e) => cambiar('beneficiario_oneroso_nombre', e.target.value)}
                    maxLength={160}
                    data-testid="campo-beneficiario_oneroso_nombre"
                  />
                </Campo>
                <Campo id="beneficiario_oneroso_documento" label="Documento del beneficiario" error={err('beneficiario_oneroso_documento')}>
                  <input
                    id="beneficiario_oneroso_documento"
                    className={clase('beneficiario_oneroso_documento')}
                    value={form.beneficiario_oneroso_documento}
                    onChange={(e) => cambiar('beneficiario_oneroso_documento', e.target.value)}
                    maxLength={30}
                    data-testid="campo-beneficiario_oneroso_documento"
                  />
                </Campo>
                <div className="field">
                  <label className="lbl">Beneficiario en la remisión</label>
                  <div style={{ display: 'flex', alignItems: 'center', height: 42 }}>
                    <Switch
                      on={form.beneficiario_en_remision}
                      onToggle={() => cambiar('beneficiario_en_remision', !form.beneficiario_en_remision)}
                      label="Beneficiario en la remisión"
                      testId="campo-beneficiario_en_remision"
                    />
                  </div>
                </div>
              </>
            )}
          </div>
        </Seccion>

        <Seccion titulo="Prima y cobro" descripcion="Se re-liquida al guardar; lo pagado no cambia">
          {datos.anexos.cantidad > 0 && (
            <p className="hint" data-testid="edicion-anexos" style={{ marginTop: 0 }}>
              La póliza tiene {datos.anexos.cantidad === 1 ? '1 anexo' : `${datos.anexos.cantidad} anexos`} con prima ({pesos(datos.anexos.prima_neta)}).
              La prima neta que editas es la inicial: el total será la inicial más los anexos.
            </p>
          )}
          <div className="fgrid">
            <Campo id="prima_neta" label="Prima neta inicial" requerido error={err('prima_neta')}>
              <input
                id="prima_neta"
                className={clase('prima_neta', ' money')}
                inputMode="numeric"
                value={miles(form.prima_neta)}
                onChange={(e) => cambiar('prima_neta', soloDigitos(e.target.value))}
                disabled={b.dinero !== ''}
                title={b.dinero || undefined}
                data-testid="campo-prima_neta"
              />
            </Campo>
            <Campo id="periodicidad" label="Periodicidad del pago" error={err('periodicidad')}>
              <select
                id="periodicidad"
                className="sel"
                style={{ height: 42 }}
                value={form.periodicidad}
                onChange={(e) => cambiar('periodicidad', e.target.value as Periodicidad)}
                disabled={b.periodicidad !== ''}
                data-testid="campo-periodicidad"
              >
                {form.periodicidad === '' && <option value="">Sin definir</option>}
                {PERIODICIDADES.map((p) => (
                  <option key={p.valor} value={p.valor}>{p.texto}</option>
                ))}
              </select>
            </Campo>
            <Campo id="valor_asegurado" label="Valor asegurado" error={err('valor_asegurado')}>
              <input
                id="valor_asegurado"
                className={clase('valor_asegurado', ' money')}
                inputMode="numeric"
                value={miles(form.valor_asegurado)}
                onChange={(e) => cambiar('valor_asegurado', soloDigitos(e.target.value))}
                disabled={b.dinero !== ''}
                data-testid="campo-valor_asegurado"
              />
            </Campo>
            <Campo id="gastos_expedicion" label="Gastos de expedición" error={err('gastos_expedicion')}>
              <input
                id="gastos_expedicion"
                className={clase('gastos_expedicion', ' money')}
                inputMode="numeric"
                value={miles(form.gastos_expedicion)}
                onChange={(e) => cambiar('gastos_expedicion', soloDigitos(e.target.value))}
                disabled={b.dinero !== ''}
                data-testid="campo-gastos_expedicion"
              />
            </Campo>
            <Campo id="pct_iva" label="% IVA" error={err('pct_iva')}>
              <input
                id="pct_iva"
                className={clase('pct_iva')}
                value={form.pct_iva}
                onChange={(e) => cambiar('pct_iva', e.target.value)}
                disabled={b.dinero !== ''}
                data-testid="campo-pct_iva"
              />
            </Campo>
            {/* HU-020 RN-2: el porcentaje de comisión sólo para quien puede verlo. */}
            {datos.ve_comision && (
              <Campo id="pct_comision" label="% Comisión" error={err('pct_comision')}>
                <input
                  id="pct_comision"
                  className={clase('pct_comision')}
                  value={form.pct_comision}
                  onChange={(e) => cambiar('pct_comision', e.target.value)}
                  disabled={b.dinero !== ''}
                  data-testid="campo-pct_comision"
                />
              </Campo>
            )}
          </div>
        </Seccion>

        <Seccion titulo="Vendedor y observaciones" descripcion="La comisión y la cuenta dueña siguen al vendedor">
          <div className="fgrid">
            <Campo id="vendedor" label="Vendedor asignado" requerido error={err('vendedor_id')} testError="vendedor_id">
              <select
                id="vendedor"
                className={clase('vendedor_id')}
                value={form.vendedor_id ?? ''}
                onChange={(e) => cambiar('vendedor_id', e.target.value === '' ? null : Number(e.target.value))}
                data-testid="campo-vendedor_id"
              >
                {form.vendedor_id === null && <option value="">Seleccionar…</option>}
                {datos.opciones.vendedores.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.nombre}{v.sede ? ` · ${v.sede}` : ''}{v.activo ? '' : ' (inactivo)'}
                  </option>
                ))}
              </select>
            </Campo>
            <div className="field full">
              <label className="lbl" htmlFor="observaciones">Observaciones</label>
              <textarea
                id="observaciones"
                className="inp"
                rows={3}
                maxLength={MAX_OBSERVACIONES}
                value={form.observaciones}
                onChange={(e) => cambiar('observaciones', e.target.value)}
                data-testid="campo-observaciones"
              />
              {err('observaciones') && <span className="hint err" role="alert">{err('observaciones')}</span>}
            </div>
          </div>
        </Seccion>
      </div>
    </>
  );
}

function Seccion({ titulo, descripcion, children }: { titulo: string; descripcion: string; children: ReactNode }) {
  return (
    <div className="card fsec">
      <div className="fsec-h">
        <div className="fsec-ic">
          <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
            <path d="M14 2v6h6M8 13h8M8 17h5" />
          </svg>
        </div>
        <div>
          <div className="fsec-t">{titulo}</div>
          <div className="fsec-d">{descripcion}</div>
        </div>
      </div>
      <div className="fsec-b">{children}</div>
    </div>
  );
}

function Campo({
  id,
  label,
  requerido,
  error,
  aviso,
  testError,
  children,
}: {
  id: string;
  label: string;
  requerido?: boolean;
  error?: string;
  /** El texto de `error` es un aviso (no un error), p. ej. un campo bloqueado. */
  aviso?: boolean;
  testError?: string;
  children: ReactNode;
}) {
  return (
    <div className="field">
      <label className="lbl" htmlFor={id}>
        {label} {requerido && <span className="req">*</span>}
      </label>
      {children}
      {error && (
        <span className={`hint${aviso ? '' : ' err'}`} role={aviso ? undefined : 'alert'} data-testid={`error-${testError ?? id}`}>
          {error}
        </span>
      )}
    </div>
  );
}
