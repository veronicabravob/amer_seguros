import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { erroresPorCampo } from '../../api/aseguradoras';
import {
  CATEGORIAS,
  ESTADOS_CIVILES,
  GENEROS,
  NOMBRE_TIPO_DOCUMENTO,
  PREFERENCIAS,
  TIPOS_CLIENTE,
  TIPOS_DOCUMENTO_POR_TIPO,
  TIPOS_DOCUMENTO_REPRESENTANTE,
  actualizarBorrador,
  clienteVacio,
  crearCliente,
  editarCliente,
  entradaDe,
  hayDatosParaDuplicados,
  obtenerBorrador,
  obtenerCliente,
  posiblesDuplicados,
  validarCliente,
  validarDocumento,
  type ClienteEntrada,
  type PosibleDuplicado,
  type TipoCliente,
  type TipoDocumento,
} from '../../api/clientes';
import { hoyIso } from '../../api/expediente';
import { useConsulta } from '../../api/useConsulta';
import Modal from '../../components/ui/Modal';
import Switch from '../../components/ui/Switch';
import { ANIO_MINIMO, LIMITES } from '../../data/limites';

type Campo = keyof ClienteEntrada;

/** HU-040: al salir de estos campos se buscan clientes que podrían ser el mismo. */
const CAMPOS_DUPLICADOS: ReadonlySet<Campo> = new Set<Campo>([
  'nombres',
  'apellidos',
  'razon_social',
  'documento',
  'telefono',
  'correo',
]);

function tipoDe(valor: string | null): TipoCliente {
  return TIPOS_CLIENTE.includes(valor as TipoCliente) ? (valor as TipoCliente) : 'Persona';
}

function idDe(valor: string | null): number | null {
  return valor !== null && /^\d+$/.test(valor) ? Number(valor) : null;
}

/**
 * Alta de cliente (HU-009): `/clientes/nuevo?tipo=Persona|Empresa|Consorcio`, retomar un
 * borrador con `/clientes/nuevo?borrador=<id>`, o editar un cliente (HU-011) en
 * `/clientes/<id>/editar`.
 */
export default function ClienteFormPage() {
  const { id } = useParams<{ id: string }>();
  if (id !== undefined) return <EdicionCliente id={idDe(id)} />;
  return <AltaCliente />;
}

function EdicionCliente({ id }: { id: number | null }) {
  const carga = useConsulta((signal) => obtenerCliente(id ?? 0, signal), [id], {
    activa: id !== null,
  });
  if (id === null) return <ErrorDeCarga mensaje="Cliente no encontrado" />;
  if (carga.error !== null) {
    return <ErrorDeCarga mensaje={carga.error.estado === 404 ? 'Cliente no encontrado' : carga.error.message} />;
  }
  if (carga.datos === null) return <div className="card empty">Cargando cliente…</div>;
  return (
    <FormularioCliente
      key={carga.datos.id}
      tipo={carga.datos.tipo}
      inicial={entradaDe(carga.datos)}
      borradorId={null}
      clienteId={carga.datos.id}
      polizasEmitidas={carga.datos.polizas}
    />
  );
}

function AltaCliente() {
  const [params] = useSearchParams();
  const borradorId = idDe(params.get('borrador'));
  const carga = useConsulta((signal) => obtenerBorrador(borradorId ?? 0, signal), [borradorId], {
    activa: borradorId !== null,
  });

  if (borradorId !== null) {
    if (carga.error !== null) return <ErrorDeCarga mensaje={carga.error.message} />;
    if (carga.datos === null) return <div className="card empty">Cargando borrador…</div>;
    return (
      <FormularioCliente
        key={carga.datos.id}
        tipo={carga.datos.tipo}
        inicial={entradaDe(carga.datos)}
        borradorId={carga.datos.id}
        clienteId={null}
        polizasEmitidas={0}
      />
    );
  }
  const tipo = tipoDe(params.get('tipo'));
  return (
    <FormularioCliente
      key={tipo}
      tipo={tipo}
      inicial={clienteVacio(tipo)}
      borradorId={null}
      clienteId={null}
      polizasEmitidas={0}
    />
  );
}

function ErrorDeCarga({ mensaje }: { mensaje: string }) {
  const navigate = useNavigate();
  return (
    <>
      <div className="det-back" onClick={() => navigate('/clientes')}>
        Volver a clientes
      </div>
      <div className="card empty" data-testid="cliente-form-error">
        {mensaje}
      </div>
    </>
  );
}

type PropsFormulario = {
  tipo: TipoCliente;
  inicial: ClienteEntrada;
  borradorId: number | null;
  /** HU-011: el cliente que se edita (o `null` en un alta). */
  clienteId: number | null;
  /** HU-011 CA-2: con pólizas emitidas el documento no se edita. */
  polizasEmitidas: number;
};

function FormularioCliente({ tipo, inicial, borradorId, clienteId, polizasEmitidas }: PropsFormulario) {
  const navigate = useNavigate();
  const persona = tipo === 'Persona';
  const editando = clienteId !== null;
  const documentoBloqueado = editando && polizasEmitidas > 0;
  const volver = editando ? `/clientes/${clienteId}` : '/clientes';
  const [valores, setValores] = useState<ClienteEntrada>(inicial);
  const [errores, setErrores] = useState<Record<string, string>>({});
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [confirmarSalida, setConfirmarSalida] = useState(false);
  const [duplicados, setDuplicados] = useState<PosibleDuplicado[]>([]);
  // Sólo cuenta la última consulta: una respuesta vieja no pisa a una más nueva.
  const consultaDuplicados = useRef(0);

  const hayCambios = useMemo(
    () => JSON.stringify(valores) !== JSON.stringify(inicial),
    [valores, inicial],
  );

  // Aviso del navegador si se cierra la pestaña con cambios (CA-7).
  useEffect(() => {
    if (!hayCambios) return;
    const avisar = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener('beforeunload', avisar);
    return () => window.removeEventListener('beforeunload', avisar);
  }, [hayCambios]);

  const cambiar = <C extends Campo>(campo: C, valor: ClienteEntrada[C]) => {
    setValores((v) => ({ ...v, [campo]: valor }));
    setErrores((previos) => {
      if (!(campo in previos)) return previos;
      const siguientes = { ...previos };
      delete siguientes[campo];
      return siguientes;
    });
  };

  const salir = () => (hayCambios ? setConfirmarSalida(true) : navigate(volver));

  // Decisión abierta 4: el documento se valida al salir del campo, no sólo al guardar.
  const revisarDocumento = async () => {
    if (valores.documento.trim() === '') return;
    try {
      const r = await validarDocumento(
        valores.tipo_documento,
        valores.documento,
        borradorId ?? clienteId ?? undefined,
      );
      if (!r.disponible) setErrores((e) => ({ ...e, documento: r.mensaje }));
      else if (r.documento !== valores.documento) cambiar('documento', r.documento);
    } catch {
      // Sin red la validación en vivo se omite: el guardado vuelve a validar.
    }
  };

  // HU-040: aviso (no bloqueo) de clientes registrados que podrían ser el mismo.
  const revisarDuplicados = async () => {
    if (editando) return;
    const consulta = ++consultaDuplicados.current;
    if (!hayDatosParaDuplicados(valores)) {
      setDuplicados([]);
      return;
    }
    try {
      const encontrados = await posiblesDuplicados(valores, borradorId ?? undefined);
      if (consulta === consultaDuplicados.current) setDuplicados(encontrados);
    } catch {
      // Sin red el aviso se omite: no impide crear el cliente.
    }
  };

  const enviar = async (borrador: boolean) => {
    setErrorGeneral(null);
    const locales = validarCliente(tipo, valores, borrador);
    if (Object.keys(locales).length > 0) {
      setErrores(locales);
      return;
    }
    setEnviando(true);
    try {
      if (clienteId !== null) {
        await editarCliente(clienteId, valores);
        navigate(volver);
        return;
      }
      if (borradorId !== null) await actualizarBorrador(borradorId, valores, borrador);
      else await crearCliente(tipo, valores, borrador);
      // CA-2: el alta vuelve al filtro Prospectos, donde el nuevo queda primero.
      navigate(borrador ? '/clientes' : '/clientes?estado=Prospecto');
    } catch (fallo) {
      const porCampo = erroresPorCampo(fallo);
      setErrores(porCampo);
      if (Object.keys(porCampo).length === 0) {
        setErrorGeneral(fallo instanceof Error ? fallo.message : 'No se pudo guardar el cliente');
      }
    } finally {
      setEnviando(false);
    }
  };

  const texto = (
    campo: Campo,
    etiqueta: string,
    opciones: {
      req?: boolean;
      placeholder?: string;
      full?: boolean;
      tipoInput?: string;
      alSalir?: () => void;
      deshabilitado?: boolean;
      max?: string;
    } = {},
  ) => (
    <CampoForm etiqueta={etiqueta} campo={campo} req={opciones.req} full={opciones.full} error={errores[campo]}>
      <input
        id={`cli-${campo}`}
        className={`inp${errores[campo] ? ' err' : ''}`}
        type={opciones.tipoInput ?? 'text'}
        placeholder={opciones.placeholder ?? etiqueta}
        value={valores[campo] as string}
        onChange={(e) => cambiar(campo, e.target.value as never)}
        onBlur={() => {
          opciones.alSalir?.();
          if (CAMPOS_DUPLICADOS.has(campo)) void revisarDuplicados();
        }}
        disabled={opciones.deshabilitado}
        maxLength={(LIMITES.cliente as Record<string, number>)[campo]}
        min={opciones.tipoInput === 'date' ? `${ANIO_MINIMO}-01-01` : undefined}
        max={opciones.max ?? (opciones.tipoInput === 'date' ? hoyIso() : undefined)}
        aria-invalid={errores[campo] ? true : undefined}
        data-testid={`campo-${campo}`}
      />
    </CampoForm>
  );

  const lista = (campo: Campo, etiqueta: string, opciones: readonly string[], vacio = 'Seleccionar…') => (
    <CampoForm etiqueta={etiqueta} campo={campo} error={errores[campo]}>
      <select
        id={`cli-${campo}`}
        className="inp"
        value={valores[campo] as string}
        onChange={(e) => cambiar(campo, e.target.value as never)}
        data-testid={`campo-${campo}`}
      >
        <option value="">{vacio}</option>
        {opciones.map((o) => (
          <option key={o} value={o}>
            {o}
          </option>
        ))}
      </select>
    </CampoForm>
  );

  const interruptor = (campo: Campo, etiqueta: string, ultimo = false) => (
    <div className="trow" style={ultimo ? { borderBottom: 'none' } : undefined}>
      <span className="trow-l">{etiqueta}</span>
      <Switch
        on={valores[campo] as boolean}
        onToggle={() => cambiar(campo, !valores[campo] as never)}
        label={etiqueta}
        testId={`campo-${campo}`}
      />
    </div>
  );

  const tiposDocumento = TIPOS_DOCUMENTO_POR_TIPO[tipo];

  return (
    <>
      <div className="det-back" onClick={salir}>
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        {editando ? 'Volver a la ficha' : 'Volver a clientes'}
      </div>

      <div className="cf-bar">
        <div>
          <div className="h1" style={{ fontSize: 19 }}>
            {editando ? 'Editar cliente' : borradorId !== null ? 'Retomar borrador' : 'Nuevo cliente'}
          </div>
          <div className="psub" style={{ marginTop: 2 }} data-testid="cliente-form-tipo">
            Tipo de cliente: {tipo}
          </div>
        </div>
        <div style={{ flex: 1 }} />
        <button className="btn btn-gh" onClick={salir} type="button" data-testid="btn-cancelar-cliente">
          Cancelar
        </button>
        {!editando && (
          <button
            className="btn"
            type="button"
            onClick={() => enviar(true)}
            disabled={enviando}
            data-testid="btn-guardar-borrador"
          >
            Guardar borrador
          </button>
        )}
        <button
          className="btn btn-pri"
          onClick={() => enviar(false)}
          type="button"
          disabled={enviando}
          data-testid={editando ? 'btn-guardar-cliente' : 'btn-crear-cliente-form'}
        >
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
            <path d="M20 6L9 17l-5-5" />
          </svg>
          {editando ? 'Guardar cambios' : 'Crear cliente'}
        </button>
      </div>

      {errorGeneral !== null && (
        <div className="login-err" role="alert" data-testid="cliente-form-error">
          {errorGeneral}
        </div>
      )}

      {duplicados.length > 0 && (
        <div className="aviso-wn" role="status" data-testid="cliente-posibles-duplicados">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
            <path d="M12 9v4M12 17h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z" />
          </svg>
          <span>
            <b>Este cliente podría estar ya registrado.</b> Revísalo antes de crearlo; si es otra
            persona o empresa, puedes continuar.
            {duplicados.map((d) => (
              <span key={d.id} style={{ display: 'block', marginTop: 4 }} data-testid="cliente-duplicado">
                <Link to={`/clientes/${d.id}`} target="_blank" rel="noreferrer" data-testid="cliente-duplicado-link">
                  {d.nombre}
                </Link>{' '}
                · {d.tipo_documento} {d.documento || 'sin documento'} · {d.estado} — {d.motivos.join(', ')}
              </span>
            ))}
          </span>
        </div>
      )}

      <div className="cf-grid">
        <Seccion titulo="Datos principales" descripcion="Identificación del cliente" icono={ICONO_PERSONA}>
          <div className="fgrid">
            {persona ? (
              <>
                {texto('nombres', 'Nombres', { req: true })}
                {texto('apellidos', 'Apellidos', { req: true })}
              </>
            ) : (
              texto('razon_social', tipo === 'Consorcio' ? 'Nombre del consorcio' : 'Razón social', {
                req: true,
                full: true,
              })
            )}
            <CampoForm etiqueta="Tipo de documento" campo="tipo_documento" req error={errores.tipo_documento}>
              <select
                id="cli-tipo_documento"
                className="inp"
                value={valores.tipo_documento}
                onChange={(e) => cambiar('tipo_documento', e.target.value as TipoDocumento)}
                disabled={tiposDocumento.length === 1 || documentoBloqueado}
                data-testid="campo-tipo_documento"
              >
                {tiposDocumento.map((t) => (
                  <option key={t} value={t}>
                    {NOMBRE_TIPO_DOCUMENTO[t]}
                  </option>
                ))}
              </select>
            </CampoForm>
            {texto('documento', 'Número de documento', {
              req: true,
              placeholder: valores.tipo_documento === 'NIT' ? 'Ej. 900.123.456-8' : 'Número de documento',
              alSalir: revisarDocumento,
              deshabilitado: documentoBloqueado,
            })}
            {documentoBloqueado && (
              <div className="hint field full" data-testid="documento-bloqueado">
                El cliente tiene pólizas emitidas: el documento sólo se cambia con una corrección
                administrativa.
              </div>
            )}
            {persona && (
              <>
                {lista('genero', 'Género', GENEROS)}
                {texto('fecha_nacimiento', 'Fecha de nacimiento', { tipoInput: 'date' })}
              </>
            )}
          </div>
          <div className="field" style={{ marginTop: 16 }}>
            <label className="lbl" htmlFor="cli-observaciones">
              Observaciones
            </label>
            <textarea
              id="cli-observaciones"
              className="inp"
              style={{ height: 74, paddingTop: 10 }}
              placeholder="Notas internas sobre el cliente"
              value={valores.observaciones}
              onChange={(e) => cambiar('observaciones', e.target.value)}
              maxLength={LIMITES.cliente.observaciones}
              data-testid="campo-observaciones"
            />
          </div>
        </Seccion>

        {!persona && (
          <Seccion
            titulo="Representante legal"
            descripcion="Quien firma y responde por la empresa (opcional)"
            icono={ICONO_REPRESENTANTE}
          >
            <div className="fgrid" data-testid="seccion-representante">
              {texto('representante_nombre', 'Nombre completo', { full: true, placeholder: 'Nombres y apellidos' })}
              <CampoForm
                etiqueta="Tipo de documento"
                campo="representante_tipo_documento"
                error={errores.representante_tipo_documento}
              >
                <select
                  id="cli-representante_tipo_documento"
                  className="inp"
                  value={valores.representante_tipo_documento}
                  onChange={(e) => cambiar('representante_tipo_documento', e.target.value)}
                  data-testid="campo-representante_tipo_documento"
                >
                  {TIPOS_DOCUMENTO_REPRESENTANTE.map((t) => (
                    <option key={t} value={t}>
                      {NOMBRE_TIPO_DOCUMENTO[t]}
                    </option>
                  ))}
                </select>
              </CampoForm>
              {texto('representante_documento', 'Número de documento', { placeholder: 'Ej. 52.111.222' })}
              {texto('representante_fecha_nacimiento', 'Fecha de nacimiento', { tipoInput: 'date', max: hoyIso() })}
            </div>
          </Seccion>
        )}

        <Seccion titulo="Datos de contacto" descripcion="Ubicación y medios de contacto" icono={ICONO_UBICACION}>
          <div className="fgrid">
            {texto('pais', 'País')}
            {texto('departamento', 'Departamento')}
            {texto('ciudad', 'Ciudad')}
            {texto('telefono', 'Teléfono', { req: true, placeholder: '+57' })}
            {texto('direccion', 'Dirección', { full: true, placeholder: 'Dirección de residencia o empresa' })}
            {texto('correo', 'Correo electrónico', { full: true, placeholder: 'correo@ejemplo.com', tipoInput: 'email' })}
          </div>
        </Seccion>

        <Seccion titulo="Información CRM" descripcion="Perfil comercial y patrimonial" icono={ICONO_CRM}>
          <div className="fgrid">
            {persona && lista('estado_civil', 'Estado civil', ESTADOS_CIVILES)}
            {texto('ingreso_mensual', 'Ingreso mensual', { placeholder: '$ 0' })}
            {texto('patrimonio', 'Patrimonio', { placeholder: '$ 0' })}
            {lista('categoria', 'Categoría', CATEGORIAS)}
            {texto('referido_por', 'Referido por', { placeholder: 'Quién lo refirió' })}
          </div>
          <div style={{ marginTop: 8 }}>
            {interruptor('casa_propia', 'Casa propia')}
            {persona && interruptor('tiene_hijos', 'Tiene hijos')}
            {interruptor('vehiculo_propio', 'Vehículo propio')}
            {interruptor('autoriza_datos', 'Autoriza tratamiento de datos', true)}
            <div className="hint" data-testid="autoriza-datos-info">
              {valores.autoriza_datos
                ? 'Se registrará la fecha y el usuario que registra la autorización.'
                : 'Sin autorización no se enviarán correos automáticos al cliente.'}
            </div>
          </div>
        </Seccion>

        <Seccion titulo="Notificaciones" descripcion="Correos automáticos al cliente" icono={ICONO_CORREO}>
          {PREFERENCIAS.map((p) => (
            <div className="notif-row" key={p.campo}>
              <span>{p.etiqueta}</span>
              <Switch
                small
                on={valores[p.campo]}
                onToggle={() => cambiar(p.campo, !valores[p.campo])}
                label={p.etiqueta}
                testId={`campo-${p.campo}`}
              />
            </div>
          ))}
        </Seccion>
      </div>

      {confirmarSalida && (
        <Modal title="Descartar cambios" onClose={() => setConfirmarSalida(false)}>
          <div data-testid="modal-descartar">
            <p style={{ fontSize: 13.5, color: 'var(--ink2)' }}>
              Hay cambios sin guardar. ¿Quieres descartarlos y salir?
            </p>
            <div style={{ display: 'flex', gap: 10, marginTop: 16 }}>
              <button
                className="btn"
                style={{ flex: 1 }}
                type="button"
                onClick={() => setConfirmarSalida(false)}
                data-testid="btn-seguir-editando"
              >
                Seguir editando
              </button>
              <button
                className="btn btn-pri"
                style={{ flex: 1, justifyContent: 'center' }}
                type="button"
                onClick={() => navigate(volver)}
                data-testid="btn-descartar-cambios"
              >
                Descartar cambios
              </button>
            </div>
          </div>
        </Modal>
      )}
    </>
  );
}

function CampoForm({
  etiqueta,
  campo,
  req,
  full,
  error,
  children,
}: {
  etiqueta: string;
  campo: string;
  req?: boolean;
  full?: boolean;
  error?: string;
  children: ReactNode;
}) {
  return (
    <div className={`field${full ? ' full' : ''}`}>
      <label className="lbl" htmlFor={`cli-${campo}`}>
        {etiqueta} {req && <span className="req">*</span>}
      </label>
      {children}
      {error && (
        <span className="hint err" role="alert" data-testid={`error-${campo}`}>
          {error}
        </span>
      )}
    </div>
  );
}

function Seccion({
  titulo,
  descripcion,
  icono,
  children,
}: {
  titulo: string;
  descripcion: string;
  icono: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="card fsec">
      <div className="fsec-h">
        <div className="fsec-ic">{icono}</div>
        <div>
          <div className="fsec-t">{titulo}</div>
          <div className="fsec-d">{descripcion}</div>
        </div>
      </div>
      <div className="fsec-b">{children}</div>
    </div>
  );
}

const ICONO_PERSONA = (
  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
    <circle cx="12" cy="8" r="4" />
    <path d="M4 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1" />
  </svg>
);

const ICONO_REPRESENTANTE = (
  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
    <circle cx="9" cy="7" r="4" />
    <path d="M2 21v-1a6 6 0 0 1 6-6h2" />
    <path d="M16 13l2 2 4-4" />
  </svg>
);

const ICONO_UBICACION = (
  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
    <path d="M21 10c0 7-9 12-9 12s-9-5-9-12a9 9 0 0 1 18 0z" />
    <circle cx="12" cy="10" r="3" />
  </svg>
);

const ICONO_CRM = (
  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
    <path d="M3 3v18h18" />
    <path d="M18 17V9M13 17V5M8 17v-4" />
  </svg>
);

const ICONO_CORREO = (
  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
    <rect x="2" y="4" width="20" height="16" rx="2" />
    <path d="M22 7l-10 5L2 7" />
  </svg>
);
