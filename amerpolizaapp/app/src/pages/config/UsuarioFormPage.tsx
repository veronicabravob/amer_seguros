import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { erroresPorCampo } from '../../api/aseguradoras';
import { listarSedes } from '../../api/sedes';
import {
  cambiarEstadoUsuario,
  crearUsuario,
  editarUsuario,
  formularioDe,
  obtenerUsuario,
  PERFIL_COMERCIAL,
  PERFILES,
  pideDocumentoVendedor,
  TIPOS_DOCUMENTO_VENDEDOR,
  USUARIO_VACIO,
  validarUsuario,
  type Perfil,
  type UsuarioApi,
  type UsuarioFormulario,
} from '../../api/usuarios';
import { useConsulta } from '../../api/useConsulta';
import Switch from '../../components/ui/Switch';
import { LIMITES } from '../../data/limites';

type Campo = keyof UsuarioFormulario;

/**
 * HU-019 — alta y edición de una cuenta (`/configuracion/usuarios/nuevo[?id=N]`).
 *
 * El Administrador define la contraseña (design D2); en la edición es opcional. Activar y
 * desactivar una cuenta existente es una acción aparte (CA-5, CA-6).
 *
 * HU-041: el Asesor comercial queda con su vendedor. Sin vendedor enlazado, el formulario pide
 * su documento y el API crea el vendedor con los datos de la cuenta (o enlaza el que ya tenga
 * ese documento); con vendedor, lo muestra con enlace a su ficha y deja cambiarlo.
 */
export default function UsuarioFormPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const idTexto = params.get('id');
  const id = idTexto !== null && /^\d+$/.test(idTexto) ? Number(idTexto) : null;
  const editando = id !== null;
  const back = () => navigate('/configuracion/usuarios');

  const [valores, setValores] = useState<UsuarioFormulario>(USUARIO_VACIO);
  const [activa, setActiva] = useState(true);
  const [errores, setErrores] = useState<Record<string, string>>({});
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  // HU-041: con un vendedor ya enlazado, el documento sólo se pide al pulsar «Cambiar vendedor».
  const [cambiandoVendedor, setCambiandoVendedor] = useState(false);

  const sedes = useConsulta((signal) => listarSedes('', signal), []);
  const carga = useConsulta((signal) => obtenerUsuario(id ?? 0, signal), [id], {
    activa: editando,
  });

  useEffect(() => {
    if (carga.datos === null) return;
    setValores(formularioDe(carga.datos));
    setActiva(carga.datos.activo);
  }, [carga.datos]);

  const enlazado = editando && carga.datos !== null && carga.datos.vendedor_id !== null ? carga.datos : null;
  const pideDocumento = pideDocumentoVendedor(valores, enlazado !== null) || cambiandoVendedor;
  const verVendedor = valores.rol === PERFIL_COMERCIAL || enlazado !== null;

  const cambiar = (campo: Campo, valor: string) => {
    setValores((v) => ({ ...v, [campo]: valor }));
    setErrores((previos) => {
      const siguientes = { ...previos };
      delete siguientes[campo];
      // La confirmación depende de la contraseña: cambiar una limpia el error de la otra.
      if (campo === 'password') delete siguientes.password_confirmacion;
      return siguientes;
    });
  };

  const guardar = async () => {
    setErrorGeneral(null);
    const previos = validarUsuario(valores, {
      creando: !editando,
      conVendedor: enlazado !== null && !cambiandoVendedor,
    });
    if (Object.keys(previos).length > 0) {
      setErrores(previos);
      return;
    }
    setEnviando(true);
    try {
      const cuerpo = pideDocumento ? valores : { ...valores, vendedor_documento: '' };
      const guardada: UsuarioApi =
        id !== null ? await editarUsuario(id, cuerpo) : await crearUsuario(cuerpo, activa);
      // HU-041: si se creó el vendedor, el listado avisa completar su comisión.
      navigate('/configuracion/usuarios', {
        state: guardada.vendedor_creado
          ? { vendedorCreado: { id: guardada.vendedor_id, nombre: guardada.vendedor } }
          : null,
      });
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
      const actualizado = await cambiarEstadoUsuario(id, !activa);
      setActiva(actualizado.activo);
    } catch (fallo) {
      setErrorGeneral(fallo instanceof Error ? fallo.message : 'No se pudo cambiar el estado');
    } finally {
      setEnviando(false);
    }
  };

  const error = (campo: Campo) =>
    errores[campo] ? (
      <span className="hint err" role="alert" data-testid={`error-${campo}`}>
        {errores[campo]}
      </span>
    ) : null;

  const input = (
    campo: Campo,
    etiqueta: string,
    placeholder: string,
    opciones: { req?: boolean; tipo?: string } = {},
  ) => (
    <div className="field" key={campo}>
      <label className="lbl" htmlFor={`usr-${campo}`}>
        {etiqueta} {opciones.req && <span className="req">*</span>}
      </label>
      <input
        id={`usr-${campo}`}
        className={`inp${errores[campo] ? ' err' : ''}`}
        type={opciones.tipo ?? 'text'}
        placeholder={placeholder}
        value={valores[campo]}
        onChange={(e) => cambiar(campo, e.target.value)}
        maxLength={(LIMITES.usuario as Record<string, number>)[campo] ?? LIMITES.usuario.password}
        aria-invalid={errores[campo] ? true : undefined}
        autoComplete={opciones.tipo === 'password' ? 'new-password' : 'off'}
        data-testid={`campo-${campo}`}
      />
      {error(campo)}
    </div>
  );

  if (editando && carga.error !== null) {
    return (
      <>
        <div className="det-back" onClick={back}>
          Volver a usuarios
        </div>
        <div className="card empty" data-testid="usuario-error">
          {carga.error.message}
        </div>
      </>
    );
  }

  return (
    <>
      <div className="det-back" onClick={back}>
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        Volver a usuarios
      </div>

      <div className="cf-bar">
        <div>
          <div className="h1" style={{ fontSize: 19 }}>
            {editando ? 'Editar usuario' : 'Nuevo usuario'}
          </div>
          <div className="psub" style={{ marginTop: 2 }} data-testid="usuario-subtitulo">
            {editando
              ? `Cuenta ${activa ? 'activa' : 'inactiva'} · datos, perfil y acceso`
              : 'Crea una cuenta de acceso para el equipo'}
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
            data-testid="btn-estado-usuario"
          >
            {activa ? 'Desactivar' : 'Activar'}
          </button>
        )}
        <button
          className="btn btn-pri"
          type="button"
          onClick={guardar}
          disabled={enviando || (editando && carga.cargando)}
          data-testid="btn-guardar-usuario"
        >
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
            <path d="M20 6L9 17l-5-5" />
          </svg>
          {editando ? 'Guardar cambios' : 'Crear usuario'}
        </button>
      </div>

      {errorGeneral !== null && (
        <div className="login-err" role="alert" data-testid="usuario-error">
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
              <div className="fsec-d">Identificación y contacto de la persona</div>
            </div>
          </div>
          <div className="fsec-b">
            <div className="fgrid">
              {input('nombre', 'Nombre completo', 'Nombres y apellidos', { req: true })}
              {input('correo', 'Correo', 'correo@amerseguros.com', { req: true, tipo: 'email' })}
              {input('telefono', 'Celular', '+57')}
            </div>
          </div>
        </div>

        <div className="card fsec">
          <div className="fsec-h">
            <div className="fsec-ic">
              <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M12 2 4 5v6c0 5 3.5 8 8 10 4.5-2 8-5 8-10V5z" />
                <path d="M9 12l2 2 4-4" />
              </svg>
            </div>
            <div>
              <div className="fsec-t">Perfil y acceso</div>
              <div className="fsec-d">Rol, sede y estado de la cuenta</div>
            </div>
          </div>
          <div className="fsec-b">
            <div className="fgrid">
              <div className="field">
                <label className="lbl" htmlFor="usr-rol">Perfil <span className="req">*</span></label>
                <select
                  id="usr-rol"
                  className={`inp${errores.rol ? ' err' : ''}`}
                  value={valores.rol}
                  onChange={(e) => cambiar('rol', e.target.value as Perfil | '')}
                  aria-invalid={errores.rol ? true : undefined}
                  data-testid="campo-rol"
                >
                  <option value="">Seleccionar…</option>
                  {PERFILES.map((p) => (
                    <option key={p} value={p}>
                      {p}
                    </option>
                  ))}
                </select>
                {error('rol')}
              </div>
              <div className="field">
                <label className="lbl" htmlFor="usr-sede_id">Sede <span className="req">*</span></label>
                <select
                  id="usr-sede_id"
                  className={`inp${errores.sede_id ? ' err' : ''}`}
                  value={valores.sede_id}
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
            {!editando && (
              <div className="trow" style={{ marginTop: 6, borderBottom: 'none' }}>
                <span className="trow-l">Cuenta activa</span>
                <Switch on={activa} onToggle={() => setActiva((v) => !v)} />
              </div>
            )}
          </div>
        </div>

        {verVendedor && (
          <div className="card fsec" id="vendedor" data-testid="usuario-seccion-vendedor">
            <div className="fsec-h">
              <div className="fsec-ic">
                <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
                  <circle cx="9" cy="7" r="4" />
                  <path d="M19 8v6M22 11h-6" />
                </svg>
              </div>
              <div>
                <div className="fsec-t">Vendedor</div>
                <div className="fsec-d">El comercial emite pólizas a nombre de su vendedor</div>
              </div>
            </div>
            <div className="fsec-b">
              {enlazado !== null && (
                <div className="trow" style={{ borderBottom: 'none' }}>
                  <span className="trow-l">
                    Vendedor enlazado:{' '}
                    <Link
                      to={`/configuracion/vendedores/nuevo?id=${enlazado.vendedor_id}`}
                      data-testid="usuario-vendedor-enlazado"
                    >
                      {enlazado.vendedor}
                    </Link>
                    {enlazado.vendedor_activo === false && <> · <span className="badge st-off">Inactivo</span></>}
                  </span>
                  {!cambiandoVendedor && (
                    <button
                      className="btn btn-sm"
                      type="button"
                      onClick={() => setCambiandoVendedor(true)}
                      data-testid="btn-cambiar-vendedor"
                    >
                      Cambiar vendedor
                    </button>
                  )}
                </div>
              )}
              {pideDocumento && (
                <>
                  <div className="fgrid">
                    <div className="field">
                      <label className="lbl" htmlFor="usr-vendedor_tipo_documento">
                        Tipo de documento <span className="req">*</span>
                      </label>
                      <select
                        id="usr-vendedor_tipo_documento"
                        className={`inp${errores.vendedor_tipo_documento ? ' err' : ''}`}
                        value={valores.vendedor_tipo_documento}
                        onChange={(e) => cambiar('vendedor_tipo_documento', e.target.value)}
                        data-testid="campo-vendedor_tipo_documento"
                      >
                        {TIPOS_DOCUMENTO_VENDEDOR.map((t) => (
                          <option key={t} value={t}>
                            {t}
                          </option>
                        ))}
                      </select>
                      {error('vendedor_tipo_documento')}
                    </div>
                    {input('vendedor_documento', 'Número de documento', 'Cédula del comercial', { req: true })}
                  </div>
                  <p className="hint" data-testid="usuario-vendedor-ayuda">
                    Se crea su vendedor con el nombre, correo, celular y sede de la cuenta, o se enlaza el
                    vendedor que ya tenga este documento. Su comisión queda en 0 %: complétala en
                    Configuración › Vendedores.
                  </p>
                </>
              )}
            </div>
          </div>
        )}

        <div className="card fsec">
          <div className="fsec-h">
            <div className="fsec-ic">
              <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <rect x="3" y="11" width="18" height="11" rx="2" />
                <path d="M7 11V7a5 5 0 0 1 10 0v4" />
              </svg>
            </div>
            <div>
              <div className="fsec-t">Autenticación</div>
              <div className="fsec-d">
                {editando
                  ? 'Deja la contraseña vacía para conservar la actual'
                  : 'Mínimo 8 caracteres, con letras y números'}
              </div>
            </div>
          </div>
          <div className="fsec-b">
            <div className="fgrid">
              {input('nombre_usuario', 'Nombre de usuario', 'usuario', { req: true })}
              <div className="field" />
              {input('password', 'Contraseña', '••••••••', { req: !editando, tipo: 'password' })}
              {input('password_confirmacion', 'Confirmar contraseña', '••••••••', {
                req: !editando,
                tipo: 'password',
              })}
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
