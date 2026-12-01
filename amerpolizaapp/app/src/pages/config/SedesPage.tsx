import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ApiError } from '../../api/client';
import { useConsulta } from '../../api/useConsulta';
import {
  crearSede,
  editarSede,
  eliminarSede,
  listarSedes,
  type SedeApi,
  type SedeEntrada,
} from '../../api/sedes';
import Modal from '../../components/ui/Modal';
import Switch from '../../components/ui/Switch';
import { LIMITE_BUSQUEDA, LIMITES } from '../../data/limites';

type CampoTexto = 'nombre' | 'correo' | 'telefono' | 'direccion' | 'ciudad';

const CAMPOS: { campo: CampoTexto; etiqueta: string; placeholder: string; tipo?: string }[] = [
  { campo: 'nombre', etiqueta: 'Nombre', placeholder: 'Nombre de la sede' },
  { campo: 'correo', etiqueta: 'Email', placeholder: 'correo@amerseguros.com', tipo: 'email' },
  { campo: 'telefono', etiqueta: 'Teléfono', placeholder: '+57' },
  { campo: 'direccion', etiqueta: 'Dirección', placeholder: 'Dirección de la sede' },
  { campo: 'ciudad', etiqueta: 'Ciudad', placeholder: 'Ciudad de la sede' },
];

const VACIA: SedeEntrada = {
  nombre: '',
  correo: '',
  telefono: '',
  direccion: '',
  ciudad: '',
  es_principal: false,
};

type Errores = { campos: Partial<Record<string, string>>; general: string | null };
const SIN_ERRORES: Errores = { campos: {}, general: null };

/** Un error del API va bajo su campo si lo trae; si no, arriba del formulario. */
function erroresDe(fallo: unknown): Errores {
  if (fallo instanceof ApiError && fallo.campo) {
    return { campos: { [fallo.campo]: fallo.message }, general: null };
  }
  const mensaje = fallo instanceof Error ? fallo.message : 'No se pudo completar la operación';
  return { campos: {}, general: mensaje };
}

function AvisoError({ mensaje, testid }: { mensaje: string; testid: string }) {
  return (
    <div className="login-err" role="alert" data-testid={testid}>
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
        <circle cx="12" cy="12" r="9" />
        <path d="M12 7v6" />
        <path d="M12 16.5v.5" />
      </svg>
      {mensaje}
    </div>
  );
}

export default function SedesPage() {
  const navigate = useNavigate();
  const [search, setSearch] = useState('');
  const { datos, error, cargando, recargar } = useConsulta(
    (signal) => listarSedes(search, signal),
    [search],
  );
  const sedes = datos ?? [];

  // Modal de alta/edición: `null` cerrado, `'nueva'` alta, o la sede que se edita.
  const [editando, setEditando] = useState<SedeApi | 'nueva' | null>(null);
  const [form, setForm] = useState<SedeEntrada>(VACIA);
  const [errores, setErrores] = useState<Errores>(SIN_ERRORES);
  const [guardando, setGuardando] = useState(false);

  const [porEliminar, setPorEliminar] = useState<SedeApi | null>(null);
  const [errorEliminar, setErrorEliminar] = useState<string | null>(null);

  function abrirAlta() {
    setForm(VACIA);
    setErrores(SIN_ERRORES);
    setEditando('nueva');
  }

  function abrirEdicion(sede: SedeApi) {
    const { nombre, correo, telefono, direccion, ciudad, es_principal } = sede;
    setForm({ nombre, correo, telefono, direccion, ciudad, es_principal });
    setErrores(SIN_ERRORES);
    setEditando(sede);
  }

  function cerrarModal() {
    setEditando(null);
  }

  async function guardar() {
    setGuardando(true);
    setErrores(SIN_ERRORES);
    try {
      if (editando === 'nueva') await crearSede(form);
      else if (editando !== null) await editarSede(editando.id, form);
      setEditando(null);
      recargar();
    } catch (fallo) {
      setErrores(erroresDe(fallo));
    } finally {
      setGuardando(false);
    }
  }

  function abrirEliminar(sede: SedeApi) {
    setErrorEliminar(null);
    setPorEliminar(sede);
  }

  async function confirmarEliminar() {
    if (porEliminar === null) return;
    try {
      await eliminarSede(porEliminar.id);
      setPorEliminar(null);
      recargar();
    } catch (fallo) {
      setErrorEliminar(fallo instanceof Error ? fallo.message : 'No se pudo eliminar la sede');
    }
  }

  const esAlta = editando === 'nueva';

  return (
    <>
      <div className="det-back" onClick={() => navigate('/configuracion')}>
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        Volver a configuración
      </div>

      <div className="pagehd">
        <div>
          <h1 className="h1">Sedes</h1>
          <p className="psub">Oficinas y puntos de atención</p>
        </div>
        <button className="btn btn-pri" type="button" onClick={abrirAlta} data-testid="btn-crear-sede">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
            <path d="M12 5v14M5 12h14" />
          </svg>
          Crear sede
        </button>
      </div>

      <div className="toolbar">
        <div className="tb-search" style={{ maxWidth: 320 }}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="11" cy="11" r="8" />
            <path d="M21 21l-4-4" />
          </svg>
          <input
            placeholder="Buscar sede o ciudad…"
            aria-label="Buscar sede"
            maxLength={LIMITE_BUSQUEDA}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            data-testid="sede-buscador"
          />
        </div>
      </div>

      <div className="card tblwrap">
        {error !== null ? (
          <div className="empty" role="alert">
            {error.message}{' '}
            <button className="btn" type="button" onClick={recargar}>Reintentar</button>
          </div>
        ) : cargando && datos === null ? (
          <div className="empty" role="status">Cargando sedes…</div>
        ) : (
          <table className="tbl">
            <thead>
              <tr>
                <th>Sede</th>
                <th>Email</th>
                <th>Teléfono</th>
                <th>Dirección</th>
                <th>Usuarios</th>
                <th style={{ width: 70 }} />
              </tr>
            </thead>
            <tbody>
              {sedes.map((s) => (
                <tr className="prow" key={s.id} data-testid="sede-fila">
                  <td>
                    <div className="cli-row">
                      <div className="cav emp">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                          <path d="M3 21h18M5 21V7l7-4 7 4v14M9 9h.01M15 9h.01M9 13h.01M15 13h.01" />
                        </svg>
                      </div>
                      <div>
                        <div className="cli-nm" data-testid="sede-fila-nombre">{s.nombre}</div>
                        {s.es_principal && (
                          <span className="tag-new" data-testid="sede-principal">PRINCIPAL</span>
                        )}
                      </div>
                    </div>
                  </td>
                  <td>{s.correo}</td>
                  <td>{s.telefono}</td>
                  <td>
                    {s.direccion}, {s.ciudad}
                  </td>
                  <td>
                    <span className="pz-count" data-testid="sede-usuarios">{s.usuarios}</span>
                  </td>
                  <td onClick={(e) => e.stopPropagation()}>
                    <div className="rowact">
                      <button
                        className="actbtn"
                        type="button"
                        aria-label={`Editar ${s.nombre}`}
                        onClick={() => abrirEdicion(s)}
                        data-testid="sede-editar"
                      >
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                          <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
                          <path d="M18.5 2.5a2.12 2.12 0 0 1 3 3L12 15l-4 1 1-4z" />
                        </svg>
                      </button>
                      <button
                        className="actbtn"
                        type="button"
                        aria-label={`Eliminar ${s.nombre}`}
                        onClick={() => abrirEliminar(s)}
                        data-testid="sede-eliminar"
                      >
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                          <path d="M3 6h18M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
                        </svg>
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {sedes.length === 0 && (
                <tr>
                  <td colSpan={6} className="empty">No hay sedes que coincidan con la búsqueda</td>
                </tr>
              )}
            </tbody>
          </table>
        )}
      </div>

      {editando !== null && (
        <Modal title={esAlta ? 'Crear sede' : 'Editar sede'} onClose={cerrarModal}>
          {errores.general !== null && <AvisoError mensaje={errores.general} testid="sede-error" />}
          {CAMPOS.map(({ campo, etiqueta, placeholder, tipo }) => {
            const errorCampo = errores.campos[campo];
            const id = `sede-${campo}`;
            return (
              <div className="field" key={campo}>
                <label className="lbl" htmlFor={id}>
                  {etiqueta} <span className="req">*</span>
                </label>
                <input
                  id={id}
                  className="inp"
                  type={tipo ?? 'text'}
                  placeholder={placeholder}
                  value={form[campo]}
                  onChange={(e) => setForm((f) => ({ ...f, [campo]: e.target.value }))}
                  maxLength={(LIMITES.sede as Record<string, number>)[campo]}
                  aria-invalid={errorCampo !== undefined}
                  aria-describedby={errorCampo !== undefined ? `${id}-error` : undefined}
                  data-testid={id}
                />
                {errorCampo !== undefined && (
                  <span id={`${id}-error`} className="hint req" data-testid={`${id}-error`}>
                    {errorCampo}
                  </span>
                )}
              </div>
            );
          })}
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginTop: 2 }}>
            <Switch
              on={form.es_principal}
              onToggle={() => setForm((f) => ({ ...f, es_principal: !f.es_principal }))}
            />
            <span style={{ fontSize: 13, color: 'var(--ink2)' }}>Marcar como sede principal</span>
          </div>
          {errores.campos.es_principal !== undefined && (
            <span className="hint req" data-testid="sede-es_principal-error">
              {errores.campos.es_principal}
            </span>
          )}
          <div style={{ display: 'flex', gap: 10, marginTop: 8 }}>
            <button className="btn" style={{ flex: 1 }} type="button" onClick={cerrarModal}>Cancelar</button>
            <button
              className="btn btn-pri"
              style={{ flex: 2, justifyContent: 'center' }}
              type="button"
              onClick={guardar}
              disabled={guardando}
              data-testid="btn-guardar-sede"
            >
              {esAlta ? 'Crear sede' : 'Guardar cambios'}
            </button>
          </div>
        </Modal>
      )}

      {porEliminar !== null && (
        <Modal title="Eliminar sede" onClose={() => setPorEliminar(null)}>
          {errorEliminar !== null && <AvisoError mensaje={errorEliminar} testid="sede-eliminar-error" />}
          <p style={{ fontSize: 13.5, color: 'var(--ink2)' }}>
            ¿Eliminar la sede <b>{porEliminar.nombre}</b>? Esta acción no se puede deshacer.
          </p>
          <div style={{ display: 'flex', gap: 10, marginTop: 8 }}>
            <button className="btn" style={{ flex: 1 }} type="button" onClick={() => setPorEliminar(null)}>
              Cancelar
            </button>
            <button
              className="btn btn-pri"
              style={{ flex: 2, justifyContent: 'center' }}
              type="button"
              onClick={confirmarEliminar}
              data-testid="btn-confirmar-eliminar-sede"
            >
              Eliminar
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}
